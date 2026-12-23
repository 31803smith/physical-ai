//! What feeds the subscriptions: one bus subscriber for each subscribed
//! topic, shared by every client that subscribes to it, and one reader of
//! the eyes' newest frame (`camera/image`'s, [`camera_topic`]). Each runs on a thread of its own while any
//! client holds it, and ends within its next wait once the last lets go.
//! And the channels the bridge's own code publishes on ([`Made`]), which
//! need no thread.
//!
//! The camera's reader looks, and sends a frame, only while the kit is on
//! ([`KitGate`]), the privacy slide is open and the lamp is not muted, by
//! the voice's own word ([`Voice`]): the PM's conditions for letting the
//! bridge's unit see `camera/image`'s folder (c7719145864, ruling 2), the
//! third of them no longer the ring's mark but the mute (c7962976286, item 4).
//!
//! A feed keeps the newest kept (`latest`) value it has had, and a client
//! joins under the lock the feed tells under ([`Feed::join`]): the client
//! is given that value, then everything the feed has after it, so no value
//! falls between the two and none comes twice or out of order.
use crate::{camera_topic, channels};
use base64::Engine as _;
use pai_bus::{Bus, Header, Kind, Message, Now, Subscriber};
use pai_msgs::{MicrophonePrivacy, VoiceMute};
use serde_json::{Value, json};
use std::{
    collections::HashMap,
    fmt, fs, io,
    path::PathBuf,
    sync::{
        Arc, LazyLock, Mutex, MutexGuard, PoisonError, Weak,
        atomic::{AtomicBool, AtomicU8, AtomicU64, AtomicUsize, Ordering},
    },
    thread,
    time::{Duration, SystemTime, UNIX_EPOCH},
};
use tokio::sync::broadcast;

/// The bridge's name as a bus subscriber, and as a publisher.
pub const NAME: &str = "bridge";
/// How long a feed's thread waits for a message before it looks whether it
/// is still wanted: the longest a let-go topic keeps its socket.
const WAIT: Duration = Duration::from_millis(200);
/// Messages held for a client that reads slowly: one that falls further
/// behind loses the oldest.
const QUEUED: usize = 256;
/// The most feeds at once, each a thread and a socket: every topic a lamp
/// has and room to spare (Mirror subscribes to all, 118 on a lamp on 2 Dec;
/// the bus could name about 141 then).
pub const MOST_FEEDS: usize = 256;
/// A feed's thread's stack: it reads into the heap, and parses no more than
/// a sound block's header or a frame's `camera/image`.
const FEED_STACK: usize = 256 * 1024;

/// A message's publisher, its instance and its count.
pub type Key = (String, String, u64);

/// One message for every client of a feed, already in its JSON.
#[derive(Debug)]
pub struct Frame {
    /// When it was sent, in nanoseconds since 1970: Message Data's time.
    pub at_ns: u64,
    pub payload: Vec<u8>,
    /// Its publisher, instance and count, for a bus message.
    pub key: Option<Key>,
}

impl Frame {
    pub fn of(message: &Message) -> Self {
        Self {
            at_ns: ns_of_ms(message.header.at_unix_ms),
            payload: channels::payload(&message.header, &message.payload),
            key: Some((
                message.header.source.clone(),
                message.header.boot.clone(),
                message.header.seq,
            )),
        }
    }

    /// Whether this frame comes after `kept` a client was given: anything of
    /// the same publisher instance at or below its count is that value, or
    /// older, and is not sent after it.
    pub fn is_after(&self, kept: Option<&Key>) -> bool {
        match (kept, &self.key) {
            (Some((source, boot, seq)), Some((of, instance, count)))
                if source == of && boot == instance =>
            {
                count > seq
            }
            _ => true,
        }
    }
}

/// A channel the bridge's own code publishes on, as it publishes: one
/// sender for the whole process, so a module reaches it with no handle.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Made {
    /// `think/slow/events` (`crate::slow`).
    ThinkSlowEvents,
}

static THINK_SLOW_EVENTS: LazyLock<broadcast::Sender<Arc<Frame>>> =
    LazyLock::new(|| broadcast::channel(QUEUED).0);

impl Made {
    pub fn sender(self) -> &'static broadcast::Sender<Arc<Frame>> {
        match self {
            Self::ThinkSlowEvents => &THINK_SLOW_EVENTS,
        }
    }
}

/// Send `event` to every client subscribed to `made` now; with none,
/// nothing is kept.
pub fn publish_made(made: Made, event: &Value) {
    let _ = made.sender().send(Arc::new(Frame {
        at_ns: now_ns(),
        payload: event.to_string().into_bytes(),
        key: None,
    }));
}

/// The newest kept value a feed has had, with its header, to judge whether
/// it has expired when a client joins.
struct Kept {
    frame: Arc<Frame>,
    header: Header,
}

/// What a feed's thread and its holders share.
struct Told {
    sender: broadcast::Sender<Arc<Frame>>,
    /// Changed, and joined, under this lock alone.
    kept: Mutex<Option<Kept>>,
}

impl Told {
    fn kept(&self) -> MutexGuard<'_, Option<Kept>> {
        self.kept.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// A bus message to every client, and, of kind `latest`, the value a
    /// client that joins later is given first.
    fn tell(&self, message: &Message) {
        let frame = Arc::new(Frame::of(message));
        let mut kept = self.kept();
        if message.header.kind == Kind::Latest {
            *kept = Some(Kept {
                frame: frame.clone(),
                header: message.header.clone(),
            });
        }
        // Nobody listening between two subscriptions is not a fault.
        let _ = self.sender.send(frame);
    }
}

/// A feed's thread runs: someone holds the feed.
const RUNNING: u8 = 0;
/// Its last holder let go: the thread ends at its next look, unless a new
/// holder takes the feed back first.
const LET_GO: u8 = 1;
/// The thread has ended, or is ending: the feed is never taken back.
const ENDED: u8 = 2;

/// A feed while anyone holds it: dropping the last holder lets its thread
/// end, unless the feed is taken back before it looks.
pub struct Feed {
    told: Arc<Told>,
    life: Arc<AtomicU8>,
}

impl Feed {
    /// Listen from now on, and the newest kept value the feed has had unless
    /// it has expired by `now`: both under the lock the feed tells under.
    pub fn join(&self, now: &Now<'_>) -> (broadcast::Receiver<Arc<Frame>>, Option<Arc<Frame>>) {
        let kept = self.told.kept();
        let receiver = self.told.sender.subscribe();
        let value = kept
            .as_ref()
            .filter(|kept| !kept.header.expired_by(now))
            .map(|kept| kept.frame.clone());
        (receiver, value)
    }
}

impl Drop for Feed {
    fn drop(&mut self) {
        let _ = self
            .life
            .compare_exchange(RUNNING, LET_GO, Ordering::AcqRel, Ordering::Acquire);
    }
}

/// When a feed's thread ends: its feed was let go and not taken back, or
/// the bridge stops. The end is decided here alone, by one exchange, so a
/// holder taking the feed back finds it running or ended, never between.
struct Stop {
    life: Arc<AtomicU8>,
    all: Arc<AtomicBool>,
}

impl Stop {
    fn now(&self) -> bool {
        if self.all.load(Ordering::Acquire) {
            self.life.store(ENDED, Ordering::Release);
            return true;
        }
        self.life
            .compare_exchange(LET_GO, ENDED, Ordering::AcqRel, Ordering::Acquire)
            .is_ok()
    }
}

/// A feed's thread while it runs, however it ends (a panic too): counted
/// until it has ended, and its feed never taken back after.
struct Running {
    count: Arc<AtomicUsize>,
    life: Arc<AtomicU8>,
}

impl Drop for Running {
    fn drop(&mut self) {
        self.life.store(ENDED, Ordering::Release);
        self.count.fetch_sub(1, Ordering::AcqRel);
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
enum Held {
    Topic(String),
    Camera,
}

/// A feed as the bridge keeps it: its holders' handle, and what lets it be
/// taken back while its thread still runs.
struct Entry {
    feed: Weak<Feed>,
    told: Arc<Told>,
    life: Arc<AtomicU8>,
}

type Work = Box<dyn FnOnce(&Told, &Stop) + Send>;

pub struct Feeds {
    held: Mutex<HashMap<Held, Entry>>,
    /// Feed threads alive, let go or not: never more than `most`.
    running: Arc<AtomicUsize>,
    most: usize,
    stopping: Arc<AtomicBool>,
}

impl Default for Feeds {
    fn default() -> Self {
        Self::with_most(MOST_FEEDS)
    }
}

impl Feeds {
    /// Feeds of at most `most` threads at once.
    pub fn with_most(most: usize) -> Self {
        Self {
            held: Mutex::new(HashMap::new()),
            running: Arc::new(AtomicUsize::new(0)),
            most,
            stopping: Arc::new(AtomicBool::new(false)),
        }
    }

    /// The feed of a bus topic, bound now if nobody holds one, so that what
    /// is published from here on reaches it. The topic's kept value is taken
    /// here, before the feed's thread starts, as the feed's own: one
    /// published meanwhile comes to the thread as a datagram, or from the
    /// topic's file, and is never counted had unseen.
    pub fn topic(&self, bus: &Bus, topic: &str) -> io::Result<Arc<Feed>> {
        self.hold(Held::Topic(topic.to_owned()), |told| {
            let mut subscriber = bus.subscribe(topic, NAME)?;
            if let Ok(Some(message)) = subscriber.latest()
                && !message.expired
            {
                told.tell(&message);
            }
            Ok(Box::new(move |told, stop| follow(subscriber, told, stop)))
        })
    }

    /// The feed of the camera's newest frame ([`look`]), the voice's words
    /// heard while it runs ([`Voice`]): none if they can't be subscribed to.
    pub fn camera(&self, camera: Camera) -> io::Result<Arc<Feed>> {
        self.hold(Held::Camera, |_| {
            let heard = camera.voice.subscribe(&camera.bus)?;
            let from = camera.voice;
            Ok(Box::new(move |told, stop| {
                let voice = Voice::default();
                let done = AtomicBool::new(false);
                thread::scope(|scope| {
                    for (subscriber, word) in heard.into_iter().zip([&voice.slide, &voice.mute]) {
                        let done = &done;
                        scope.spawn(move || word.follow(subscriber, from, done));
                    }
                    // However the looks end, a panic too, the two let go.
                    let _done = Done(&done);
                    watch(&camera, &voice, told, stop);
                });
            }))
        })
    }

    /// Feed threads alive now.
    #[cfg(test)]
    fn running(&self) -> usize {
        self.running.load(Ordering::Acquire)
    }

    fn hold(
        &self,
        key: Held,
        start: impl FnOnce(&Told) -> io::Result<Work>,
    ) -> io::Result<Arc<Feed>> {
        let mut held = self.held.lock().unwrap_or_else(PoisonError::into_inner);
        held.retain(|_, entry| entry.life.load(Ordering::Acquire) != ENDED);
        if let Some(entry) = held.get_mut(&key) {
            if let Some(feed) = entry.feed.upgrade() {
                return Ok(feed);
            }
            // Let go a moment ago and still running: taken back, its socket
            // and kept value as they were (a page loaded again subscribes to
            // the same topics at once).
            if entry
                .life
                .compare_exchange(LET_GO, RUNNING, Ordering::AcqRel, Ordering::Acquire)
                .is_ok()
            {
                let feed = Arc::new(Feed {
                    told: entry.told.clone(),
                    life: entry.life.clone(),
                });
                entry.feed = Arc::downgrade(&feed);
                return Ok(feed);
            }
            held.remove(&key);
        }
        // Every thread counts until it has ended, a let-go one too: the most
        // holds exactly.
        if self.running.load(Ordering::Acquire) >= self.most {
            return Err(io::Error::other(format!(
                "{} topics are subscribed already, the most at once",
                self.most
            )));
        }
        let told = Arc::new(Told {
            sender: broadcast::channel(QUEUED).0,
            kept: Mutex::new(None),
        });
        let work = start(&told)?;
        let life = Arc::new(AtomicU8::new(RUNNING));
        let stop = Stop {
            life: life.clone(),
            all: self.stopping.clone(),
        };
        self.running.fetch_add(1, Ordering::AcqRel);
        let running = Running {
            count: self.running.clone(),
            life: life.clone(),
        };
        let thread_told = told.clone();
        thread::Builder::new()
            .name("lamp-bridge-feed".into())
            .stack_size(FEED_STACK)
            .spawn(move || {
                let _running = running;
                work(&thread_told, &stop);
            })?;
        let feed = Arc::new(Feed {
            told: told.clone(),
            life: life.clone(),
        });
        held.insert(
            key,
            Entry {
                feed: Arc::downgrade(&feed),
                told,
                life,
            },
        );
        Ok(feed)
    }

    /// Stop every feed, and wait at most `within` for their threads to let
    /// their sockets go.
    pub async fn stop_all(&self, within: Duration) {
        self.stopping.store(true, Ordering::Release);
        let until = tokio::time::Instant::now() + within;
        while self.running.load(Ordering::Acquire) > 0 && tokio::time::Instant::now() < until {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    }
}

/// A bus topic's messages, to every client of its feed.
fn follow(mut subscriber: Subscriber, told: &Told, stop: &Stop) {
    let mut failing = false;
    while !stop.now() {
        match subscriber.recv(WAIT) {
            Ok(Some(message)) => {
                failing = false;
                told.tell(&message);
            }
            Ok(None) => {}
            Err(error) => {
                if !failing {
                    eprintln!(
                        "pai-bridge: reading {} failed, trying again: {error}",
                        subscriber.topic()
                    );
                }
                failing = true;
                thread::sleep(WAIT);
            }
        }
    }
}

/// Where the camera's frames are read.
#[derive(Clone, Debug)]
pub struct Camera {
    pub bus: Bus,
    /// The eyes' folder for `camera/image`'s file (`RUN/pai-eyes-image`,
    /// [`camera_topic::FOLDER`]): a message's frame is read only from its
    /// `camera.jpg`.
    pub folder: PathBuf,
    /// How often the frame is looked at: 200 ms, at most 5 frames a second.
    pub every: Duration,
    /// A frame captured longer ago than this when it is looked at is stale
    /// (1 s, [`camera_topic::FRESH`]).
    pub fresh: Duration,
    /// A file written at each look while a client is subscribed, so a
    /// virtual lamp opens its simulated camera for it ([`WANTED`]). None on a
    /// lamp: nothing is written.
    pub wanted: Option<PathBuf>,
    /// Whether the kit is on, asked first at each look: off, nothing is read
    /// or sent.
    pub kit: KitGate,
    /// Who the voice's words are taken from.
    pub voice: VoiceFrom,
    /// The frames' files opened so far by this camera's looks, as
    /// pai-control counts its own (`camera_topic::Topic::reads`).
    pub reads: Arc<AtomicU64>,
}

impl Camera {
    /// How many times a look opened a frame's file.
    #[cfg(test)]
    fn reads(&self) -> u64 {
        self.reads.load(Ordering::Relaxed)
    }
}

/// Whether the developer kit is on now: the app's Connect SDK switch, which
/// the organiser CLI writes too, validated as pai-control and pai-setup
/// validate it (`pai_msgs::kit`). Read at every look of the camera, so a
/// switch turned off stops `camera/jpeg` within a look, whatever the unit
/// does.
#[derive(Clone)]
pub struct KitGate(Arc<dyn Fn() -> bool + Send + Sync>);

impl KitGate {
    /// A gate that is `on` when it says so: for tests.
    pub fn new(on: impl Fn() -> bool + Send + Sync + 'static) -> Self {
        Self(Arc::new(on))
    }

    /// The lamp's own switch, root's
    /// `/etc/systemd/system/pai-control.service.d/developer.conf`
    /// (`pai_msgs::kit::on`): what the product's unit reads.
    pub fn lamp() -> Self {
        Self::new(pai_msgs::kit::on)
    }

    /// The switch in the file `flag` (`--kit-flag`), validated as the lamp's
    /// is but owned by this process's user, as pai-control reads a
    /// simulator's (`pai_msgs::kit::read`).
    pub fn flag(flag: PathBuf) -> Self {
        Self::new(move || {
            pai_msgs::kit::read(&flag, rustix::process::geteuid().as_raw()).unwrap_or(false)
        })
    }

    /// Whether the kit is on now. On by default. Unreadable or untrusted settings close the gate.
    pub fn on(&self) -> bool {
        (self.0)()
    }
}

impl fmt::Debug for KitGate {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("KitGate")
    }
}

/// A privacy lease said this long ago or more is a closed slide:
/// pai-control's `watch::PRIVACY_LAPSE_US`, a voice that stalls stops
/// renewing it.
pub const PRIVACY_LAPSE_US: u64 = 1_000_000;
/// A mute said this long ago or more is a muted lamp: pai-control's
/// `watch::MUTE_LAPSE_US`, the voice says it every second.
pub const MUTE_LAPSE_US: u64 = 3_000_000;

/// The voice's service, the one writer of `voice/privacy` and `voice/mute`
/// on a lamp, as the kernel names each message's sender.
const VOICE_SERVICE: &[pai_bus::Writer] = &[pai_bus::Writer::new("pai-voice.service", "root")];
/// The voice's name in its messages' headers.
const VOICE: &str = "voice";

/// Who the voice's words are taken from.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum VoiceFrom {
    /// The voice's service alone ([`VOICE_SERVICE`]): a lamp's.
    Service,
    /// A simulator's voice, which no service runs and, off Linux, no kernel
    /// names: a message whose header names the voice.
    Simulator,
}

impl VoiceFrom {
    /// The slide's and the mute's subscribers on `bus`.
    fn subscribe(self, bus: &Bus) -> io::Result<[Subscriber; 2]> {
        let on = |topic, type_name| match self {
            Self::Service => bus.subscribe_from(topic, NAME, type_name, VOICE_SERVICE),
            Self::Simulator => bus.subscribe_typed(topic, NAME, type_name),
        };
        Ok([
            on(MicrophonePrivacy::TOPIC, MicrophonePrivacy::TYPE)?,
            on(VoiceMute::TOPIC, VoiceMute::TYPE)?,
        ])
    }
}

/// What the voice last said of the slide and of its mute, as pai-control's
/// watch judges them: each closed until it was heard, when it says so, when
/// it can't be read, and once it is old.
struct Voice {
    slide: Word,
    mute: Word,
}

impl Default for Voice {
    fn default() -> Self {
        Self {
            slide: Word::new(PRIVACY_LAPSE_US, |lease| {
                lease["permitted"] == true && lease["physical_muted"] != true
            }),
            // Whatever muted it: asleep, a button, the restart guard, an app.
            mute: Word::new(MUTE_LAPSE_US, |mute| mute["muted"] == false),
        }
    }
}

impl Voice {
    /// Whether the slide is open and the lamp not muted at `now_us`.
    fn open(&self, now_us: u64) -> bool {
        self.slide.open(now_us) && self.mute.open(now_us)
    }
}

/// One of the voice's words.
struct Word {
    /// When the newest was said, on this boot's monotonic clock, if it
    /// opens; 0 if it closes, or none was heard.
    said_us: AtomicU64,
    good_us: u64,
    opens: fn(&Value) -> bool,
}

impl Word {
    fn new(good_us: u64, opens: fn(&Value) -> bool) -> Self {
        Self {
            said_us: AtomicU64::new(0),
            good_us,
            opens,
        }
    }

    fn open(&self, now_us: u64) -> bool {
        let said_us = self.said_us.load(Ordering::Acquire);
        said_us != 0 && now_us.saturating_sub(said_us) < self.good_us
    }

    fn take(&self, message: &Message, from: VoiceFrom) {
        if from == VoiceFrom::Simulator && message.header.source != VOICE {
            return;
        }
        let opens = message.json().is_ok_and(|said| (self.opens)(&said));
        let said_us = if opens { message.header.at_us } else { 0 };
        self.said_us.store(said_us, Ordering::Release);
    }

    /// Each word as it comes, until `done`.
    fn follow(&self, mut subscriber: Subscriber, from: VoiceFrom, done: &AtomicBool) {
        while !done.load(Ordering::Acquire) {
            match subscriber.recv(WAIT) {
                Ok(Some(message)) => self.take(&message, from),
                Ok(None) => {}
                // What was heard grows old, and closes.
                Err(_) => thread::sleep(WAIT),
            }
        }
    }
}

/// Sets its flag when it goes.
struct Done<'a>(&'a AtomicBool);

impl Drop for Done<'_> {
    fn drop(&mut self) {
        self.0.store(true, Ordering::Release);
    }
}

/// The virtual lamp's container alone sets this (its entrypoint), to a file
/// in its own run folder.
pub const WANTED: &str = "PAI_BRIDGE_CAMERA_WANTED";

/// [`Camera::wanted`] from the environment: an absolute path, or none.
pub fn wanted_file(environment: impl Fn(&str) -> Option<std::ffi::OsString>) -> Option<PathBuf> {
    environment(WANTED)
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
}

/// The newest frame, each new one once, while the camera may be read
/// ([`look`]).
fn watch(camera: &Camera, voice: &Voice, told: &Told, stop: &Stop) {
    let mut last = None;
    while !stop.now() {
        if let Some(frame) = look(camera, voice, &mut last) {
            let _ = told.sender.send(Arc::new(frame));
        }
        thread::sleep(camera.every);
    }
}

/// Whether the camera may be read now: the kit on, asked before anything
/// else, the slide open and the lamp not muted.
fn open(camera: &Camera, voice: &Voice) -> bool {
    camera.kit.on() && voice.open(camera.bus.now().monotonic_us)
}

/// One look: nothing is read or sent unless the camera is [`open`], asked
/// again once the frame is read, as pai-control asks before a frame leaves.
fn look(camera: &Camera, voice: &Voice, last: &mut Option<u64>) -> Option<Frame> {
    if !open(camera, voice) {
        return None;
    }
    if let Some(wanted) = &camera.wanted {
        let _ = fs::write(wanted, b"");
    }
    let frame = newest(camera, last).ok()?;
    open(camera, voice).then_some(frame)
}

/// The frame `camera/image`'s kept message names, as a
/// `foxglove.CompressedImage` of the file's own bytes, as the camera made it
/// (nothing decoded or encoded again: [`camera_topic`] says why), if the
/// message and its file pass every check ([`camera_topic::read`]) and its
/// capture stamp is not the one sent last (`last`); else why not. A frame
/// refused is tried again at the next look: one caught replaced comes with
/// its own message.
fn newest(camera: &Camera, last: &mut Option<u64>) -> Result<Frame, String> {
    let kept = camera
        .bus
        .latest(pai_msgs::ImageRef::TOPIC)
        .map_err(|error| error.to_string())?
        .ok_or("no message")?;
    if kept.expired {
        return Err("expired".into());
    }
    let said = camera_topic::Said::of(&kept).ok_or("not an ImageRef")?;
    let stamp = said.image.stamp.to_bits();
    if *last == Some(stamp) {
        return Err("sent already".into());
    }
    let now_us = camera.bus.now().monotonic_us;
    camera.reads.fetch_add(1, Ordering::Relaxed);
    let jpeg = camera_topic::read(&camera.folder, &said, now_us, camera.fresh)?;
    *last = Some(stamp);
    Ok(compressed_image(said.captured_unix_us(), &jpeg))
}

/// `foxglove.CompressedImage` in JSON, taken `at_unix_us` (microseconds
/// since 1970): the JPEG in base64, which a browser shows as
/// `data:image/jpeg;base64,…`.
fn compressed_image(at_unix_us: u64, jpeg: &[u8]) -> Frame {
    let since = Duration::from_micros(at_unix_us);
    let payload = json!({
        "timestamp": {"sec": since.as_secs(), "nsec": since.subsec_nanos()},
        "frame_id": "camera",
        "data": base64::engine::general_purpose::STANDARD.encode(jpeg),
        "format": "jpeg",
    });
    Frame {
        at_ns: u64::try_from(since.as_nanos()).unwrap_or(u64::MAX),
        payload: payload.to_string().into_bytes(),
        key: None,
    }
}

/// Milliseconds since 1970 as nanoseconds, or now for a stamp of 0.
pub fn ns_of_ms(ms: u64) -> u64 {
    if ms == 0 {
        return now_ns();
    }
    ms.saturating_mul(1_000_000)
}

pub fn now_ns() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |since| {
            u64::try_from(since.as_nanos()).unwrap_or(u64::MAX)
        })
}

#[cfg(test)]
mod tests {
    use super::*;
    use pai_bus::Declaration;
    use std::{path::Path, time::Instant};

    /// A scratch bus root of a test's own.
    struct Root(PathBuf);

    impl Root {
        fn new(name: &str) -> Self {
            let root = PathBuf::from(format!("/tmp/lbr-src-{}-{name}", std::process::id()));
            let _ = fs::remove_dir_all(&root);
            fs::create_dir_all(root.join("bus")).unwrap();
            Self(root)
        }

        fn bus(&self) -> Bus {
            Bus::new(self.0.join("bus"))
                .unwrap()
                .rescan_every(Duration::from_millis(10))
        }
    }

    impl Drop for Root {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    fn json_of(frame: &Frame) -> Value {
        serde_json::from_slice(&frame.payload).unwrap()
    }

    /// What a client is given: the kept value, then each later frame after
    /// it, until `until` is seen or two seconds pass.
    fn given(feed: &Feed, bus: &Bus, until: &Value) -> Vec<Value> {
        let (mut receiver, kept) = feed.join(&bus.now());
        let kept_key = kept.as_ref().and_then(|frame| frame.key.clone());
        let mut seen: Vec<Value> = kept.iter().map(|frame| json_of(frame)).collect();
        let deadline = Instant::now() + Duration::from_secs(2);
        while !seen.contains(until) && Instant::now() < deadline {
            match receiver.try_recv() {
                Ok(frame) if frame.is_after(kept_key.as_ref()) => seen.push(json_of(&frame)),
                Ok(_) | Err(broadcast::error::TryRecvError::Lagged(_)) => {}
                Err(_) => thread::sleep(Duration::from_millis(5)),
            }
        }
        seen
    }

    #[test]
    fn a_value_published_as_a_feed_starts_is_given_once_after_the_kept_one() {
        let root = Root::new("start");
        let bus = root.bus();
        let declared = Declaration::new("test_msgs/State", 1, Kind::Latest);
        let mut state = bus
            .publisher_declared("test/state", &declared, "fixture")
            .unwrap();
        state.publish_json(1, &json!("A")).unwrap();
        for _ in 0..20 {
            let feeds = Feeds::default();
            let feed = feeds.topic(&bus, "test/state").unwrap();
            // Published as the feed starts, before any client joins: it is the
            // kept value given, or a live one after it, never taken unseen.
            state.publish_json(2, &json!("B")).unwrap();
            let seen = given(&feed, &bus, &json!("B"));
            assert_eq!(seen.last(), Some(&json!("B")), "{seen:?}");
            assert_eq!(seen.iter().filter(|value| **value == json!("B")).count(), 1);
            state.publish_json(3, &json!("A")).unwrap();
        }
    }

    #[test]
    fn an_expired_kept_value_is_not_given() {
        let root = Root::new("expired");
        let bus = root.bus();
        let declared =
            Declaration::new("test_msgs/Brief", 1, Kind::Latest).lasting(Duration::from_millis(1));
        let mut brief = bus
            .publisher_declared("test/brief", &declared, "fixture")
            .unwrap();
        brief.publish_json(1, &json!("old")).unwrap();
        // Past its 1 ms and the bus's 50 ms grace.
        thread::sleep(Duration::from_millis(120));
        let feeds = Feeds::default();
        let feed = feeds.topic(&bus, "test/brief").unwrap();
        let (_receiver, kept) = feed.join(&bus.now());
        assert!(kept.is_none(), "an expired value is not given");
    }

    #[test]
    fn nothing_at_or_below_the_kept_count_of_its_publisher_follows_it() {
        let frame = |source: &str, boot: &str, seq: u64| Frame {
            at_ns: 1,
            payload: Vec::new(),
            key: Some((source.into(), boot.into(), seq)),
        };
        let kept: Key = ("body".into(), "b1".into(), 5);
        assert!(!frame("body", "b1", 4).is_after(Some(&kept)), "older");
        assert!(!frame("body", "b1", 5).is_after(Some(&kept)), "the same");
        assert!(frame("body", "b1", 6).is_after(Some(&kept)));
        assert!(
            frame("body", "b2", 1).is_after(Some(&kept)),
            "a new instance"
        );
        assert!(
            frame("voice", "b1", 1).is_after(Some(&kept)),
            "another publisher"
        );
        assert!(frame("body", "b1", 1).is_after(None));
    }

    #[test]
    fn the_most_feeds_holds_exactly_while_let_go_threads_end() {
        let root = Root::new("most");
        let bus = root.bus();
        let feeds = Feeds::with_most(4);
        let first: Vec<Arc<Feed>> = (0..4)
            .map(|n| feeds.topic(&bus, &format!("old/t{n}")).unwrap())
            .collect();
        assert!(feeds.topic(&bus, "old/t4").is_err(), "a fifth is refused");
        drop(first);
        // Let go, their threads still in their wait: other topics wait for
        // the places, and never more than four threads run.
        let mut new = Vec::new();
        let deadline = Instant::now() + Duration::from_secs(3);
        while new.len() < 4 {
            assert!(feeds.running() <= 4, "{} threads", feeds.running());
            match feeds.topic(&bus, &format!("new/t{}", new.len())) {
                Ok(feed) => new.push(feed),
                Err(_) => {
                    assert!(Instant::now() < deadline, "no place came free");
                    thread::sleep(Duration::from_millis(5));
                }
            }
        }
        assert!(feeds.running() <= 4, "{} threads", feeds.running());
    }

    #[test]
    fn a_feed_let_go_is_taken_back_while_its_thread_runs() {
        let root = Root::new("back");
        let bus = root.bus();
        let feeds = Feeds::with_most(1);
        // A thread that looked in the very moment its feed was let go ends,
        // and its place comes free once it has: never two at once.
        let free = |feeds: &Feeds| {
            let deadline = Instant::now() + Duration::from_secs(1);
            while feeds.running() > 0 {
                assert!(Instant::now() < deadline, "the place never came free");
                thread::sleep(Duration::from_millis(5));
            }
        };
        let mut taken_back = 0;
        for _ in 0..10 {
            let feed = match feeds.topic(&bus, "back/state") {
                Ok(feed) => feed,
                Err(_) => {
                    free(&feeds);
                    feeds.topic(&bus, "back/state").unwrap()
                }
            };
            let was = Arc::as_ptr(&feed.told);
            drop(feed);
            match feeds.topic(&bus, "back/state") {
                Ok(again) => taken_back += usize::from(Arc::as_ptr(&again.told) == was),
                Err(_) => free(&feeds),
            }
            assert!(feeds.running() <= 1, "{} threads", feeds.running());
        }
        assert!(taken_back > 0, "never taken back");
    }

    /// The eyes' folder for `camera/image`'s file under `root`, made, and a
    /// camera that reads it on `bus`.
    fn camera_of(root: &Root, bus: &Bus) -> Camera {
        let folder = root.0.join(camera_topic::FOLDER);
        fs::create_dir_all(&folder).unwrap();
        Camera {
            bus: bus.clone(),
            folder,
            every: Duration::from_millis(10),
            fresh: camera_topic::FRESH,
            wanted: None,
            kit: KitGate::new(|| true),
            voice: VoiceFrom::Simulator,
            reads: Arc::default(),
        }
    }

    fn eyes(bus: &Bus, source: &str) -> pai_bus::Publisher {
        bus.publisher_declared(
            pai_msgs::ImageRef::TOPIC,
            &pai_msgs::ImageRef::declaration(),
            source,
        )
        .unwrap()
    }

    /// `camera/image` said now for `path`, captured 5 ms before: its stamp.
    fn say(publisher: &mut pai_bus::Publisher, path: &Path, size: (u32, u32)) -> f64 {
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_secs_f64()
            - 0.005;
        publisher
            .publish_json(
                pai_bus::monotonic_us(),
                &pai_msgs::ImageRef {
                    path: path.display().to_string(),
                    width: size.0,
                    height: size.1,
                    encoding: "jpeg".into(),
                    stamp,
                },
            )
            .unwrap();
        stamp
    }

    fn sent_jpeg(frame: &Frame) -> Vec<u8> {
        base64::engine::general_purpose::STANDARD
            .decode(json_of(frame)["data"].as_str().unwrap())
            .unwrap()
    }

    #[test]
    fn a_camera_frame_is_sent_once_as_the_camera_made_it_with_its_capture_time() {
        let root = Root::new("camera");
        let bus = root.bus();
        let camera = camera_of(&root, &bus);
        let file = camera.folder.join(camera_topic::FILE);
        let mut last = None;
        assert_eq!(
            newest(&camera, &mut last).err().as_deref(),
            Some("no message"),
            "no frame without a message"
        );
        let full = camera_topic::test_frame(1_280, 960);
        fs::write(&file, &full).unwrap();
        let mut publisher = eyes(&bus, camera_topic::EYES_SOURCE);
        let stamp = say(&mut publisher, &file, (1_280, 960));
        let frame = newest(&camera, &mut last).expect("the eyes' frame");
        let sent = json_of(&frame);
        assert_eq!(sent["format"], "jpeg");
        assert_eq!(sent["frame_id"], "camera");
        // The camera's own bytes, at its own 1280 by 960.
        let jpeg = sent_jpeg(&frame);
        assert_eq!(jpeg, full);
        assert_eq!(camera_topic::jpeg_size(&jpeg), Some((1_280, 960)));
        // The capture's time, to the microsecond.
        let at = sent["timestamp"]["sec"].as_f64().unwrap()
            + sent["timestamp"]["nsec"].as_f64().unwrap() / 1e9;
        assert!((at - stamp).abs() < 2e-6, "{at} {stamp}");
        // The bus's JSON reads a float to within a unit of its last place.
        let at_us = frame.at_ns / 1_000;
        assert!(at_us.abs_diff((stamp * 1e6) as u64) <= 1, "{at_us} {stamp}");
        assert_eq!(
            newest(&camera, &mut last).err().as_deref(),
            Some("sent already"),
            "the same frame once"
        );
        // The next frame, at another size the camera runs at: as it is too.
        let small = camera_topic::test_frame(320, 240);
        fs::write(&file, &small).unwrap();
        say(&mut publisher, &file, (320, 240));
        assert_eq!(sent_jpeg(&newest(&camera, &mut last).unwrap()), small);
    }

    #[test]
    fn a_frame_of_another_publisher_or_named_elsewhere_is_never_sent() {
        let root = Root::new("others");
        let bus = root.bus();
        let camera = camera_of(&root, &bus);
        let file = camera.folder.join(camera_topic::FILE);
        let frame = camera_topic::test_frame(640, 480);
        fs::write(&file, &frame).unwrap();
        let mut last = None;
        // Not the eyes': refused, though its file is the eyes' own.
        let mut fixture = eyes(&bus, "fixture");
        say(&mut fixture, &file, (640, 480));
        assert_eq!(
            newest(&camera, &mut last).err().as_deref(),
            Some("not the eyes' frame")
        );
        // The eyes', naming a file outside their folder.
        let outside = root.0.join(camera_topic::FILE);
        fs::write(&outside, &frame).unwrap();
        let mut publisher = eyes(&bus, camera_topic::EYES_SOURCE);
        say(&mut publisher, &outside, (640, 480));
        assert_eq!(
            newest(&camera, &mut last).err().as_deref(),
            Some("not the eyes' file")
        );
        // The eyes' folder hidden (`InaccessiblePaths=`): nothing.
        say(&mut publisher, &file, (640, 480));
        let hidden = Camera {
            folder: root.0.join("hidden"),
            ..camera.clone()
        };
        assert_eq!(
            newest(&hidden, &mut last).err().as_deref(),
            Some("no folder")
        );
        assert!(newest(&camera, &mut last).is_ok());
    }

    #[test]
    fn the_wanted_file_is_written_only_when_named_and_only_while_subscribed() {
        assert_eq!(wanted_file(|_| None), None, "a lamp sets nothing");
        assert_eq!(wanted_file(|_| Some("relative".into())), None);
        let root = Root::new("wanted");
        let file = root.0.join("camera-wanted");
        assert_eq!(
            wanted_file(|name| (name == WANTED).then(|| file.clone().into_os_string())),
            Some(file.clone())
        );
        let camera = |wanted: Option<PathBuf>| Camera {
            bus: root.bus(),
            folder: root.0.join(camera_topic::FOLDER),
            every: Duration::from_millis(10),
            fresh: camera_topic::FRESH,
            wanted,
            kit: KitGate::new(|| true),
            voice: VoiceFrom::Simulator,
            reads: Arc::default(),
        };
        let names = || {
            let mut names: Vec<_> = fs::read_dir(&root.0)
                .unwrap()
                .map(|entry| entry.unwrap().file_name())
                .collect();
            names.sort();
            names
        };
        let wait = |done: &dyn Fn() -> bool| {
            let deadline = Instant::now() + Duration::from_secs(5);
            while !done() {
                assert!(Instant::now() < deadline, "it never happened");
                thread::sleep(Duration::from_millis(5));
            }
        };

        // A lamp's bridge (no file named): subscribed, and nothing is made.
        let feeds = Feeds::default();
        let before = {
            let _ = root.bus();
            names()
        };
        let _says = Says::open(&root.bus());
        let feed = feeds.camera(camera(None)).unwrap();
        thread::sleep(Duration::from_millis(100));
        assert_eq!(names(), before);
        drop(feed);
        wait(&|| feeds.running() == 0);

        // Named: written while subscribed, and left alone afterwards.
        let feeds = Feeds::default();
        let feed = feeds.camera(camera(Some(file.clone()))).unwrap();
        wait(&|| file.exists());
        fs::remove_file(&file).unwrap();
        wait(&|| file.exists());
        drop(feed);
        wait(&|| feeds.running() == 0);
        fs::remove_file(&file).unwrap();
        thread::sleep(Duration::from_millis(100));
        assert!(!file.exists());
    }

    /// A thread of its own saying a `camera/image` frame every 40 ms, its
    /// file written in `folder` first, as the eyes do, until it is dropped.
    struct Eyes {
        stop: Arc<AtomicBool>,
        thread: Option<thread::JoinHandle<()>>,
    }

    impl Eyes {
        fn start(bus: &Bus, folder: &Path) -> Self {
            let mut publisher = eyes(bus, camera_topic::EYES_SOURCE);
            let file = folder.join(camera_topic::FILE);
            let frame = camera_topic::test_frame(64, 48);
            let stop = Arc::new(AtomicBool::new(false));
            let thread = thread::spawn({
                let stop = stop.clone();
                move || {
                    while !stop.load(Ordering::Acquire) {
                        let new = file.with_extension("jpg.new");
                        fs::write(&new, &frame).unwrap();
                        fs::rename(&new, &file).unwrap();
                        say(&mut publisher, &file, (64, 48));
                        thread::sleep(Duration::from_millis(40));
                    }
                }
            });
            Self {
                stop,
                thread: Some(thread),
            }
        }
    }

    impl Drop for Eyes {
        fn drop(&mut self) {
            self.stop.store(true, Ordering::Release);
            if let Some(thread) = self.thread.take() {
                let _ = thread.join();
            }
        }
    }

    /// The voice's stand-in: until it is dropped, says the privacy lease
    /// every 10 ms and the mute every 100 ms (the voice's own is every
    /// second), as `slide` and `mute` have them; none, and it says none. A
    /// change is said before the call that makes it returns, as the voice
    /// says its own at once.
    struct Says {
        slide: Arc<Mutex<(Option<bool>, pai_bus::Publisher)>>,
        mute: Arc<Mutex<(Option<Value>, pai_bus::Publisher)>>,
        stop: Arc<AtomicBool>,
        thread: Option<thread::JoinHandle<()>>,
    }

    impl Says {
        /// The slide open and the lamp not muted.
        fn open(bus: &Bus) -> Self {
            Self::start(bus, Some(true), Some(json!({"muted": false})))
        }

        fn start(bus: &Bus, slide: Option<bool>, mute: Option<Value>) -> Self {
            let slide = Arc::new(Mutex::new((slide, lease_publisher(bus, VOICE))));
            let mute = Arc::new(Mutex::new((mute, mute_publisher(bus, VOICE))));
            let stop = Arc::new(AtomicBool::new(false));
            let thread = thread::spawn({
                let (slide, mute, stop) = (slide.clone(), mute.clone(), stop.clone());
                move || {
                    for turn in 0u64.. {
                        if stop.load(Ordering::Acquire) {
                            return;
                        }
                        if let (Some(open), leases) = &mut *slide.lock().unwrap() {
                            say_lease(leases, *open);
                        }
                        if turn % 10 == 0
                            && let (Some(mute), mutes) = &mut *mute.lock().unwrap()
                        {
                            say_mute(mutes, mute);
                        }
                        thread::sleep(Duration::from_millis(10));
                    }
                }
            });
            Self {
                slide,
                mute,
                stop,
                thread: Some(thread),
            }
        }

        fn slide(&self, open: bool) {
            let (slide, leases) = &mut *self.slide.lock().unwrap();
            say_lease(leases, open);
            *slide = Some(open);
        }

        fn mute(&self, mute: Value) {
            let (said, mutes) = &mut *self.mute.lock().unwrap();
            say_mute(mutes, &mute);
            *said = Some(mute);
        }
    }

    impl Drop for Says {
        fn drop(&mut self) {
            self.stop.store(true, Ordering::Release);
            if let Some(thread) = self.thread.take() {
                let _ = thread.join();
            }
        }
    }

    fn lease_publisher(bus: &Bus, source: &str) -> pai_bus::Publisher {
        let declared = MicrophonePrivacy::declaration();
        bus.publisher_declared(MicrophonePrivacy::TOPIC, &declared, source)
            .unwrap()
    }

    fn mute_publisher(bus: &Bus, source: &str) -> pai_bus::Publisher {
        bus.publisher_declared(VoiceMute::TOPIC, &VoiceMute::declaration(), source)
            .unwrap()
    }

    /// `voice/mute` said now.
    fn say_mute(publisher: &mut pai_bus::Publisher, mute: &Value) {
        publisher
            .publish_json(pai_bus::monotonic_us(), mute)
            .unwrap();
    }

    /// `voice/privacy` said now, shaped as `MicrophonePrivacy` is where the
    /// gate reads it.
    fn say_lease(publisher: &mut pai_bus::Publisher, open: bool) {
        publisher
            .publish_json(
                pai_bus::monotonic_us(),
                &json!({"permitted": open, "physical_muted": !open, "no_slide": false}),
            )
            .unwrap();
    }

    /// Nothing is opened and nothing sent for 300 ms, once a look under way
    /// has ended and what it sent is taken.
    fn shut(camera: &Camera, frames: &mut broadcast::Receiver<Arc<Frame>>, why: &str) {
        thread::sleep(Duration::from_millis(250));
        let reads = camera.reads();
        while frames.try_recv().is_ok() {}
        let sent = frame_within(frames, Duration::from_millis(300));
        assert!(sent.is_none(), "sent: {why}");
        assert_eq!(camera.reads(), reads, "opened: {why}");
    }

    fn flows(frames: &mut broadcast::Receiver<Arc<Frame>>, why: &str) {
        while frames.try_recv().is_ok() {}
        assert!(
            frame_within(frames, Duration::from_secs(5)).is_some(),
            "nothing: {why}"
        );
    }

    /// The first frame given within `within`, if any.
    fn frame_within(
        receiver: &mut broadcast::Receiver<Arc<Frame>>,
        within: Duration,
    ) -> Option<Arc<Frame>> {
        let deadline = Instant::now() + within;
        while Instant::now() < deadline {
            match receiver.try_recv() {
                Ok(frame) => return Some(frame),
                Err(broadcast::error::TryRecvError::Lagged(_)) => {}
                Err(_) => thread::sleep(Duration::from_millis(5)),
            }
        }
        None
    }

    /// A camera feed on `camera` held, and a client of it.
    fn subscribed(feeds: &Feeds, camera: &Camera) -> (Arc<Feed>, broadcast::Receiver<Arc<Frame>>) {
        let feed = feeds.camera(camera.clone()).unwrap();
        let (receiver, _) = feed.join(&camera.bus.now());
        (feed, receiver)
    }

    /// Condition (a) of the PM's ruling (c7719145864, ruling 2): with the kit
    /// off and the eyes saying frames, no frame's file is opened and no
    /// frame goes; turned on, frames flow.
    #[test]
    fn with_the_kit_off_no_frame_is_opened_or_sent_until_it_is_on() {
        let root = Root::new("kit");
        let bus = root.bus();
        let on = Arc::new(AtomicBool::new(false));
        let camera = Camera {
            kit: KitGate::new({
                let on = on.clone();
                move || on.load(Ordering::Acquire)
            }),
            ..camera_of(&root, &bus)
        };
        let _eyes = Eyes::start(&bus, &camera.folder);
        let _says = Says::open(&bus);
        let feeds = Feeds::default();
        let (_feed, mut frames) = subscribed(&feeds, &camera);
        assert!(frame_within(&mut frames, Duration::from_millis(600)).is_none());
        assert_eq!(camera.reads(), 0, "a frame's file was opened");
        on.store(true, Ordering::Release);
        assert!(frame_within(&mut frames, Duration::from_secs(5)).is_some());
        assert!(camera.reads() > 0);
        // Off again: nothing more is opened.
        on.store(false, Ordering::Release);
        thread::sleep(Duration::from_millis(50));
        let reads = camera.reads();
        while frames.try_recv().is_ok() {}
        assert!(frame_within(&mut frames, Duration::from_millis(300)).is_none());
        assert_eq!(camera.reads(), reads);
    }

    /// A kit flag as the app writes it, owned by this user and in folders
    /// as the lamp's are, reads on; anything else off.
    #[test]
    fn kit_defaults_on_and_rechecks_off_and_invalid_settings() {
        use std::os::unix::fs::PermissionsExt as _;
        let root = Root::new("flag");
        let parent = root.0.join("kit-switch");
        let folder = parent.join("on");
        fs::create_dir_all(&folder).unwrap();
        for path in [&parent, &folder] {
            fs::set_permissions(path, fs::Permissions::from_mode(0o755)).unwrap();
        }
        let flag = folder.join("developer.conf");
        let gate = KitGate::flag(flag.clone());
        assert!(gate.on(), "default after setup");
        fs::write(&flag, pai_msgs::kit::ON).unwrap();
        fs::set_permissions(&flag, fs::Permissions::from_mode(0o644)).unwrap();
        assert!(gate.on());
        fs::write(&flag, "[Service]\nEnvironment=PAI_CONTROL=off\n").unwrap();
        assert!(!gate.on(), "explicit off");
        fs::write(&flag, "invalid").unwrap();
        assert!(!gate.on(), "unknown content");
    }

    /// Condition (b): a slide that is closed, that the voice never said
    /// anything of, or whose lease stopped coming, opens nothing and sends
    /// nothing; nor does an open one while no mute was ever heard.
    #[test]
    fn an_unheard_closed_or_stale_slide_opens_and_sends_nothing() {
        let root = Root::new("slide");
        let bus = root.bus();
        let camera = camera_of(&root, &bus);
        let _eyes = Eyes::start(&bus, &camera.folder);
        let feeds = Feeds::default();
        let (_feed, mut frames) = subscribed(&feeds, &camera);
        shut(&camera, &mut frames, "a silent voice");
        let says = Says::start(&bus, None, Some(json!({"muted": false})));
        shut(&camera, &mut frames, "no lease");
        says.slide(false);
        shut(&camera, &mut frames, "closed");
        assert_eq!(camera.reads(), 0);
        says.slide(true);
        flows(&mut frames, "open");
        // The voice stalls: closed within a second.
        drop(says);
        thread::sleep(Duration::from_micros(PRIVACY_LAPSE_US));
        shut(&camera, &mut frames, "a stale lease");
        let _says = Says::open(&bus);
        flows(&mut frames, "renewed");

        let root = Root::new("no-mute");
        let bus = root.bus();
        let camera = camera_of(&root, &bus);
        let _eyes = Eyes::start(&bus, &camera.folder);
        let _says = Says::start(&bus, Some(true), None);
        let feeds = Feeds::default();
        let (_feed, mut frames) = subscribed(&feeds, &camera);
        shut(&camera, &mut frames, "no mute heard");
        assert_eq!(camera.reads(), 0);
    }

    /// Condition (c), since c7962976286 item 4: a muted lamp opens nothing
    /// and sends nothing, whatever muted it, though its slide is open.
    /// Nothing is asked of the ring.
    #[test]
    fn a_muted_lamp_opens_and_sends_nothing_whatever_muted_it_and_unmuted_frames_flow() {
        let root = Root::new("muted");
        let bus = root.bus();
        let camera = camera_of(&root, &bus);
        let _eyes = Eyes::start(&bus, &camera.folder);
        let says = Says::open(&bus);
        let feeds = Feeds::default();
        let (_feed, mut frames) = subscribed(&feeds, &camera);
        flows(&mut frames, "open");
        for mute in [
            json!({"muted": true}),
            json!({"muted": true, "reason": "sleep", "muted_by": "sleep"}),
            json!({"muted": true, "muted_by": "restart_guard"}),
            json!({"muted": true, "control": true}),
            json!({}),
        ] {
            says.mute(mute.clone());
            shut(&camera, &mut frames, &mute.to_string());
            says.mute(json!({"muted": false}));
            flows(&mut frames, &format!("{mute} ended"));
        }
        assert_eq!(bus.declaration("light/mark").unwrap(), None);
    }

    #[test]
    fn a_word_opens_only_while_it_is_fresh() {
        let voice = Voice::default();
        let at = 10_000_000;
        assert!(!voice.open(at), "unheard");
        voice.slide.said_us.store(at, Ordering::Release);
        assert!(!voice.open(at), "no mute heard");
        voice.mute.said_us.store(at, Ordering::Release);
        assert!(voice.open(at));
        assert!(voice.open(at + PRIVACY_LAPSE_US - 1));
        assert!(!voice.open(at + PRIVACY_LAPSE_US));
        assert!(voice.mute.open(at + MUTE_LAPSE_US - 1));
        assert!(!voice.mute.open(at + MUTE_LAPSE_US));
    }

    /// On a lamp the kernel names the sender: only the voice's service
    /// opens the camera, whatever a message's header says, and another's
    /// word leaves the gate as it was. A simulator's goes by the header.
    #[test]
    fn only_the_voice_s_own_word_opens_the_camera() {
        let root = Root::new("words");
        let bus = root.bus();
        let sender = Arc::new(Mutex::new(("pai-skills.service", 0)));
        let named = sender.clone();
        let mut heard = bus
            .subscribe_from_naming(
                VoiceMute::TOPIC,
                NAME,
                VoiceMute::TYPE,
                VOICE_SERVICE,
                Box::new(move |_| {
                    let (unit, uid) = *named.lock().unwrap();
                    Some(pai_bus::caller::Caller {
                        unit: Some(unit.to_owned()),
                        uid,
                        pid: std::process::id(),
                    })
                }),
            )
            .unwrap();
        let [_, mut real] = VoiceFrom::Service.subscribe(&bus).unwrap();
        let mut says = mute_publisher(&bus, VOICE);
        let mute = Voice::default().mute;
        let mut say = |muted: bool| {
            say_mute(&mut says, &json!({"muted": muted}));
            while let Some(message) = heard.recv(Duration::from_millis(200)).unwrap() {
                mute.take(&message, VoiceFrom::Service);
            }
            mute.open(pai_bus::monotonic_us())
        };
        assert!(!say(false), "another service's");
        *sender.lock().unwrap() = ("pai-voice.service", 1_000);
        assert!(!say(false), "another user's service of that name");
        *sender.lock().unwrap() = ("pai-voice.service", 0);
        assert!(say(false), "the voice's");
        *sender.lock().unwrap() = ("pai-skills.service", 0);
        assert!(say(true), "another's word closed it");
        *sender.lock().unwrap() = ("pai-voice.service", 0);
        assert!(!say(true));
        // This process is not the voice's service.
        assert!(real.recv(Duration::from_millis(200)).unwrap().is_none());

        let mut heard = bus
            .subscribe_typed(VoiceMute::TOPIC, "simulated", VoiceMute::TYPE)
            .unwrap();
        let mut simulated = |source: &str| {
            say_mute(&mut mute_publisher(&bus, source), &json!({"muted": false}));
            while let Some(message) = heard.recv(Duration::from_millis(200)).unwrap() {
                if !message.json().unwrap()["muted"].as_bool().unwrap() {
                    mute.take(&message, VoiceFrom::Simulator);
                }
            }
            mute.open(pai_bus::monotonic_us())
        };
        assert!(!simulated(NAME));
        assert!(simulated(VOICE));
    }
}
