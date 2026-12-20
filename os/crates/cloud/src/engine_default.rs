//! The lamp's default agent chosen in the owner's app (#6492):
//! `engines.default` (`{"engine": "<name>"}`, any engine Harness reports on
//! the lamp: "hermes", "openclaw", "claude", "codex", …), with the same
//! switches as `engines.install` (`crate::update`). pai-cloud keeps no list of
//! engines: it refuses only an empty or missing name, and hands any other to
//! pai-tasks' route for the app ([`crate::harness_sign_in::SOCKET`]) as one
//! JSON line, `{"op":"app_engine_default","engine":…}`; pai-tasks decides
//! whether that engine is on the lamp and keeps the choice, and answers
//! `{"default":…, "chosen_in_app":true}` or a refusal's code
//! (`engine_unknown`, `engine_not_installed`, `engine_default_unsaved`),
//! passed on as the call's error.
//!
//! `update.status`'s `engines` carries the default as pai-tasks says it
//! (`app_engine_default_state`): `default` and `default_chosen_in_app`,
//! left out when pai-tasks cannot be reached within its short wait or
//! has none, so the status never fails for it.
//!
//! The default agent's gateway (#9210, the contract agreed with App Only
//! on #9210), in `update.status`'s `engines`, the `engines.default` reply
//! and the heartbeat's `engines` ([`gateway`]): `gateway` is `switching`
//! from the switch until the default's gateway answers, and while that
//! gateway is down or still starting, with `gateway_at_unix_ms`, since
//! when, as pai-tasks says them (`direct::gateway_said`); `ready`; or
//! `failed` with `gateway_reason`, said here while pai-tasks says
//! `switching`: `not_installed` when the default's own install `state` is
//! `not_installed` or `failed` (its gateway can't come up until it is
//! installed), `gateway_failed` when its gateway unit
//! (`lamp-openclaw-gateway`, `lamp-hermes-gateway`) is `failed` in systemd,
//! past its start limit, read with `systemctl is-failed` within
//! [`crate::apps::SYSTEMCTL_WAIT`]. All left out when pai-tasks can't be
//! reached or says no `gateway`. The app's own bound (about 10 min, then
//! "Couldn't switch") adds nothing here.
use serde_json::{Map, Value, json};
use std::path::PathBuf;

/// The call's kind.
pub const KIND: &str = "engines.default";

/// Refused: no agent named (here, before pai-tasks is asked), or one
/// pai-tasks does not know.
pub const ENGINE_UNKNOWN: &str = "engine_unknown";

/// pai-tasks' unit, run as `pai`: the only one whose answers are taken on
/// the bus.
const TASKS_SERVER: &[pai_bus::service::Writer] =
    &[pai_bus::service::Writer::new("pai-tasks.service", "pai")];

/// Where pai-tasks' app default is asked: on the bus's private
/// `tasks/app_engine_default` and `tasks/app_engine_default_state` when
/// pai-cloud has a bus (#10152), else its app socket.
#[derive(Clone)]
pub enum Tasks {
    Bus(Box<OnBus>),
    Socket(PathBuf),
}

/// pai-tasks' two app-default services on the bus, each from any number
/// of threads.
#[derive(Clone)]
pub struct OnBus {
    choose: pai_bus::service::Calls,
    state: pai_bus::service::Calls,
}

impl Tasks {
    /// pai-tasks' two app-default services on `bus`, as `cloud`.
    pub fn on_bus(bus: &pai_bus::Bus) -> Self {
        let calls = |op: &str, type_name: &str| {
            pai_bus::service::Calls::new_private_from(
                bus,
                &format!("tasks/{op}"),
                type_name,
                "cloud",
                TASKS_SERVER,
            )
        };
        Self::Bus(Box::new(OnBus {
            choose: calls("app_engine_default", "pai_msgs/TasksEngineDefault"),
            state: calls(
                "app_engine_default_state",
                "pai_msgs/TasksEngineDefaultState",
            ),
        }))
    }
}

impl Tasks {
    /// [`Tasks::on_bus`] with the calls given, for a test whose server is
    /// named in the kernel's place.
    #[cfg(test)]
    fn on_bus_calls(choose: pai_bus::service::Calls, state: pai_bus::service::Calls) -> Self {
        Self::Bus(Box::new(OnBus { choose, state }))
    }
}

/// A call id no other call has: this process, when it first called, and its count.
fn call_id() -> String {
    use std::sync::{
        OnceLock,
        atomic::{AtomicU64, Ordering},
    };
    static STARTED: OnceLock<u128> = OnceLock::new();
    static CALLS: AtomicU64 = AtomicU64::new(0);
    let started = STARTED.get_or_init(|| {
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_or(0, |since| since.as_nanos())
    });
    format!(
        "{}.{started}.{}",
        std::process::id(),
        CALLS.fetch_add(1, Ordering::Relaxed)
    )
}

/// A refusal's code as pai-tasks gives it, if it is one (a short
/// lowercase word or words joined by `_`), else `unreachable`: the same
/// rule as the app socket's answers.
fn code(said: Option<&str>) -> String {
    said.filter(|code| {
        !code.is_empty()
            && code.len() <= 32
            && code.bytes().all(|b| b.is_ascii_lowercase() || b == b'_')
    })
    .unwrap_or(crate::harness_sign_in::UNREACHABLE)
    .to_owned()
}

/// One of pai-cloud's two asks of pai-tasks' app default (`line`'s `op`):
/// its answer, or the refusal's code, or `unreachable`, on the bus as on
/// the socket. On the bus pai-tasks' refusal comes back as the call's
/// error, its code as the error's words.
fn exchange(tasks: &Tasks, line: &Value) -> Result<Value, String> {
    let on_bus = match tasks {
        Tasks::Socket(socket) => return crate::harness_sign_in::exchange(socket, line),
        Tasks::Bus(on_bus) => on_bus,
    };
    let calls = match line["op"].as_str() {
        Some("app_engine_default") => &on_bus.choose,
        Some("app_engine_default_state") => &on_bus.state,
        _ => return Err(crate::harness_sign_in::UNREACHABLE.to_owned()),
    };
    let reply = match calls.call_attached(&call_id(), line, None, 0, crate::harness_sign_in::WAIT) {
        Ok((reply, _)) => reply,
        Err(error) if error.kind() == std::io::ErrorKind::Other => {
            return Err(code(Some(&error.to_string())));
        }
        Err(_) => return Err(crate::harness_sign_in::UNREACHABLE.to_owned()),
    };
    match reply.get("ok").and_then(Value::as_bool) {
        Some(true) => Ok(reply),
        Some(false) => Err(code(reply.get("error").and_then(Value::as_str))),
        None => Err(crate::harness_sign_in::UNREACHABLE.to_owned()),
    }
}
/// Refused by pai-tasks: the agent is not installed on the lamp.
pub const ENGINE_NOT_INSTALLED: &str = "engine_not_installed";

/// `engines.default` with the app's `data`, asked of pai-tasks at
/// `socket`: `{"default":…,"chosen_in_app":…}` with the gateway's fields
/// ([`gateway_of`], `engines` the agents' install states as
/// `update.status` gives them, `Null` when it has none), or the refusal's
/// code ([`ENGINE_UNKNOWN`], [`ENGINE_NOT_INSTALLED`], `unreachable`, …).
pub fn choose(tasks: &Tasks, data: &Value, engines: &Value) -> Result<Value, String> {
    // Any name: whether it is on the lamp is pai-tasks' to say (#6492).
    let engine = data["engine"]
        .as_str()
        .map(str::trim)
        .filter(|engine| !engine.is_empty())
        .ok_or(ENGINE_UNKNOWN)?;
    let said = exchange(
        tasks,
        &json!({"op": "app_engine_default", "engine": engine}),
    )?;
    let mut reply = json!({
        "default": said.get("default").cloned().unwrap_or(Value::Null),
        "chosen_in_app": said["chosen_in_app"].as_bool().unwrap_or(false),
    });
    if let Some(reply) = reply.as_object_mut() {
        reply.extend(gateway_of(&said, engines, &unit_failed));
    }
    Ok(reply)
}

/// The default as pai-tasks at `socket` says it, put in `status`'s
/// `engines` (`default`, `default_chosen_in_app`) with its gateway
/// ([`gateway_of`]); nothing when there is no `engines`, pai-tasks is not
/// reached, or it has no default.
pub fn add_to(status: &mut Value, tasks: &Tasks) {
    add_with(status, tasks, &unit_failed);
}

/// [`add_to`], with `failed` saying whether a gateway unit is `failed`.
fn add_with(status: &mut Value, tasks: &Tasks, failed: &dyn Fn(&str) -> bool) {
    let Some(engines) = status.get("engines").filter(|engines| engines.is_object()) else {
        return;
    };
    let Ok(said) = exchange(tasks, &json!({"op": "app_engine_default_state"})) else {
        return;
    };
    let Some(default) = said["default"].as_str().filter(|e| !e.trim().is_empty()) else {
        return;
    };
    let gateway = gateway_of(&said, engines, failed);
    let Some(engines) = status["engines"].as_object_mut() else {
        return;
    };
    engines.insert("default".into(), default.into());
    if let Some(chosen) = said["chosen_in_app"].as_bool() {
        engines.insert("default_chosen_in_app".into(), chosen.into());
    }
    engines.extend(gateway);
}

/// The default's gateway as pai-tasks at `socket` says it now
/// ([`gateway_of`], `engines` the agents' install states), for the
/// heartbeat: empty when pai-tasks can't be reached or has no default.
pub fn gateway(tasks: &Tasks, engines: &Value) -> Map<String, Value> {
    exchange(tasks, &json!({"op": "app_engine_default_state"}))
        .map(|said| gateway_of(&said, engines, &unit_failed))
        .unwrap_or_default()
}

/// The gateway's fields for the app (#9210, this module's head) from
/// pai-tasks' answer `said` (`default`, `gateway`, `gateway_at_unix_ms`)
/// and `engines`, the agents' install states by name: `gateway` and, with
/// `switching`, `gateway_at_unix_ms` when pai-tasks gives it; with
/// `failed`, `gateway_reason`. `failed` says whether a gateway unit is
/// `failed` in systemd, asked only while pai-tasks says `switching` and
/// the default is installed. Empty for a `gateway` pai-tasks could not
/// have said, or none.
pub fn gateway_of(
    said: &Value,
    engines: &Value,
    failed: &dyn Fn(&str) -> bool,
) -> Map<String, Value> {
    let mut fields = Map::new();
    match said["gateway"].as_str() {
        Some("ready") => {
            fields.insert("gateway".into(), "ready".into());
        }
        Some("switching") => {
            let default = said["default"].as_str().unwrap_or_default();
            let reason = if matches!(
                engines[default]["state"].as_str(),
                Some("not_installed" | "failed")
            ) {
                Some(GATEWAY_NOT_INSTALLED)
            } else if gateway_unit(default).is_some_and(failed) {
                Some(GATEWAY_FAILED)
            } else {
                None
            };
            if let Some(reason) = reason {
                fields.insert("gateway".into(), "failed".into());
                fields.insert("gateway_reason".into(), reason.into());
            } else {
                fields.insert("gateway".into(), "switching".into());
                if let Some(at) = said["gateway_at_unix_ms"].as_u64() {
                    fields.insert("gateway_at_unix_ms".into(), at.into());
                }
            }
        }
        _ => {}
    }
    fields
}

/// `gateway_reason`: the default agent itself is not installed, or its
/// last install failed.
pub const GATEWAY_NOT_INSTALLED: &str = "not_installed";
/// `gateway_reason`: the default's gateway unit is `failed` in systemd.
pub const GATEWAY_FAILED: &str = "gateway_failed";

/// The gateway unit lamp-update keeps for `engine`: OpenClaw's and
/// Hermes's only; any other engine has none here.
fn gateway_unit(engine: &str) -> Option<&'static str> {
    match engine {
        "openclaw" => Some("pai-openclaw-gateway.service"),
        "hermes" => Some("pai-hermes-gateway.service"),
        _ => None,
    }
}

/// Whether systemd says `unit` is `failed`, within
/// [`crate::apps::SYSTEMCTL_WAIT`]; no answer in time is not failed.
fn unit_failed(unit: &str) -> bool {
    crate::apps::output_within(
        pai_apps::effects::SYSTEMCTL,
        &["is-failed", "--", unit],
        crate::apps::SYSTEMCTL_WAIT,
    )
    .is_some_and(|said| said.trim() == "failed")
}

/// What the app shows for a refusal's `error`.
pub fn message_for(error: &str) -> &'static str {
    match error {
        ENGINE_UNKNOWN => "That isn't an agent this lamp knows.",
        ENGINE_NOT_INSTALLED => "That engine isn't installed on the lamp.",
        "engine_default_unsaved" => "The lamp could not keep that choice. Try again.",
        error if error.starts_with("not on this lamp: ") => {
            "Choosing the lamp's agent from the app is not turned on for this lamp."
        }
        _ => "The lamp could not be reached just now. Try again in a moment.",
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// pai-tasks' two app-default services, stand-ins on a test bus, each
    /// answering with `answer` (`op`'s reply, or a refusal's code as `Err`),
    /// both sides named in the kernel's place (#10152).
    fn on_test_bus(
        root: &std::path::Path,
        answer: fn(&str) -> Result<Value, String>,
    ) -> (Tasks, Vec<std::thread::JoinHandle<()>>) {
        use pai_bus::service::{Caller, Calls, Server, Writer};
        const CLOUD: &[Writer] = &[Writer::new("pai-cloud.service", "root")];
        const TASKS: &[Writer] = &[Writer::new("pai-tasks.service", "root")];
        fn named(unit: &str) -> Caller {
            Caller {
                pid: std::process::id(),
                uid: 0,
                unit: Some(unit.into()),
            }
        }
        let bus = pai_bus::Bus::new(root).unwrap();
        let services = [
            ("app_engine_default", "pai_msgs/TasksEngineDefault"),
            (
                "app_engine_default_state",
                "pai_msgs/TasksEngineDefaultState",
            ),
        ];
        let mut serving = Vec::new();
        for (op, type_name) in services {
            let mut server = Server::bind_private_for_test(
                &bus,
                &format!("tasks/{op}"),
                type_name,
                "tasks",
                CLOUD,
                named("pai-cloud.service"),
            )
            .unwrap();
            serving.push(std::thread::spawn(move || {
                if let Some(request) = server.recv(std::time::Duration::from_secs(5)).unwrap() {
                    assert_eq!(request.body["op"], op);
                    server.reply(request, answer(op)).unwrap();
                }
            }));
        }
        let calls = |(op, type_name): (&str, &str)| {
            Calls::new_private_from_naming(
                &bus,
                &format!("tasks/{op}"),
                type_name,
                "cloud",
                TASKS,
                std::sync::Arc::new(|| Box::new(|_| Some(named("pai-tasks.service")))),
            )
        };
        let tasks = Tasks::on_bus_calls(calls(services[0]), calls(services[1]));
        (tasks, serving)
    }

    fn short_root(tag: &str) -> std::path::PathBuf {
        let root = std::fs::canonicalize("/tmp")
            .unwrap()
            .join(format!("ed-{}-{tag}", std::process::id()));
        let _ = std::fs::remove_dir_all(&root);
        std::fs::create_dir_all(&root).unwrap();
        root
    }

    #[test]
    fn on_the_bus_the_default_is_chosen_and_read_from_lamp_tasks() {
        let root = short_root("ok");
        let (tasks, serving) = on_test_bus(&root, |_| {
            Ok(json!({"ok": true, "default": "hermes", "chosen_in_app": true}))
        });
        let reply = choose(&tasks, &json!({"engine": "hermes"}), &Value::Null).unwrap();
        assert_eq!(reply["default"], "hermes", "{reply}");
        assert_eq!(reply["chosen_in_app"], true, "{reply}");
        let mut status = json!({"engines": {"hermes": {"installed": true}}});
        add_to(&mut status, &tasks);
        assert_eq!(status["engines"]["default"], "hermes", "{status}");
        assert_eq!(status["engines"]["default_chosen_in_app"], true, "{status}");
        for thread in serving {
            thread.join().unwrap();
        }
        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    fn on_the_bus_lamp_tasks_refusal_is_passed_on_with_its_code() {
        let root = short_root("no");
        let (tasks, serving) = on_test_bus(&root, |_| Err(ENGINE_NOT_INSTALLED.into()));
        assert_eq!(
            choose(&tasks, &json!({"engine": "codex"}), &Value::Null),
            Err(ENGINE_NOT_INSTALLED.to_owned())
        );
        let mut status = json!({"engines": {}});
        add_to(&mut status, &tasks);
        assert_eq!(
            status,
            json!({"engines": {}}),
            "a refused state adds nothing"
        );
        for thread in serving {
            thread.join().unwrap();
        }
        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    fn on_the_bus_with_no_lamp_tasks_the_default_is_unreachable() {
        use pai_bus::service::{Caller, Calls, Writer};
        const TASKS: &[Writer] = &[Writer::new("pai-tasks.service", "root")];
        let root = short_root("none");
        let bus = pai_bus::Bus::new(&root).unwrap();
        let calls = |op: &str, type_name: &str| {
            Calls::new_private_from_naming(
                &bus,
                &format!("tasks/{op}"),
                type_name,
                "cloud",
                TASKS,
                std::sync::Arc::new(|| {
                    Box::new(|_| {
                        Some(Caller {
                            pid: 1,
                            uid: 0,
                            unit: Some("pai-tasks.service".into()),
                        })
                    })
                }),
            )
        };
        let tasks = Tasks::on_bus_calls(
            calls("app_engine_default", "pai_msgs/TasksEngineDefault"),
            calls(
                "app_engine_default_state",
                "pai_msgs/TasksEngineDefaultState",
            ),
        );
        assert_eq!(
            choose(&tasks, &json!({"engine": "hermes"}), &Value::Null),
            Err(crate::harness_sign_in::UNREACHABLE.to_owned())
        );
        assert!(gateway(&tasks, &json!({})).is_empty());
        let _ = std::fs::remove_dir_all(&root);
    }
    use crate::harness_sign_in::tests::{folder, tasks};

    /// #6492: the engine goes to pai-tasks as `app_engine_default`; its
    /// answer comes back; any engine name goes, a third one ("codex") as
    /// "hermes" (no list of engines here); an empty or missing name is
    /// refused before pai-tasks is asked; pai-tasks' refusal passes
    /// through; no socket, unreachable.
    #[test]
    fn the_default_is_handed_to_lamp_tasks_and_its_refusals_passed_on() {
        let dir = folder("ed");
        let asked = tasks(
            &dir,
            vec![
                r#"{"ok":true,"default":"hermes","chosen_in_app":true}"#,
                r#"{"ok":true,"default":"codex","chosen_in_app":true}"#,
                r#"{"ok":false,"error":"engine_not_installed"}"#,
            ],
        );
        let socket = dir.join("app.sock");
        assert_eq!(
            choose(
                &Tasks::Socket(socket.clone()),
                &json!({"engine": "hermes"}),
                &Value::Null
            ),
            Ok(json!({"default": "hermes", "chosen_in_app": true}))
        );
        assert_eq!(
            serde_json::from_str::<Value>(&asked.recv().unwrap()).unwrap(),
            json!({"op": "app_engine_default", "engine": "hermes"})
        );
        assert_eq!(
            choose(
                &Tasks::Socket(socket.clone()),
                &json!({"engine": " codex "}),
                &Value::Null
            ),
            Ok(json!({"default": "codex", "chosen_in_app": true}))
        );
        assert_eq!(
            serde_json::from_str::<Value>(&asked.recv().unwrap()).unwrap(),
            json!({"op": "app_engine_default", "engine": "codex"})
        );
        for data in [
            json!({"engine": ""}),
            json!({"engine": "  "}),
            json!({}),
            json!({"engine": 1}),
        ] {
            assert_eq!(
                choose(&Tasks::Socket(socket.clone()), &data, &Value::Null),
                Err(ENGINE_UNKNOWN.to_owned()),
                "{data}"
            );
        }
        assert_eq!(
            choose(
                &Tasks::Socket(socket.clone()),
                &json!({"engine": "openclaw"}),
                &Value::Null
            ),
            Err(ENGINE_NOT_INSTALLED.to_owned())
        );
        assert_eq!(
            serde_json::from_str::<Value>(&asked.recv().unwrap()).unwrap(),
            json!({"op": "app_engine_default", "engine": "openclaw"})
        );
        assert!(asked.try_recv().is_err(), "an empty name was forwarded");
        assert_eq!(
            message_for(ENGINE_NOT_INSTALLED),
            "That engine isn't installed on the lamp."
        );
        assert_eq!(
            choose(
                &Tasks::Socket(dir.join("none.sock")),
                &json!({"engine": "hermes"}),
                &Value::Null
            ),
            Err(crate::harness_sign_in::UNREACHABLE.to_owned())
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    /// #9210: pai-tasks' `switching` and its time, and `ready`, go into
    /// `update.status`'s `engines` and the `engines.default` reply as it
    /// says them; no `gateway` said, none added.
    #[test]
    fn the_gateway_and_its_time_join_the_status_and_the_reply() {
        let dir = folder("edg");
        let _asked = tasks(
            &dir,
            vec![
                r#"{"ok":true,"default":"hermes","chosen_in_app":true,"gateway":"switching","gateway_at_unix_ms":1796007879145}"#,
                r#"{"ok":true,"default":"hermes","chosen_in_app":true,"gateway":"ready"}"#,
                r#"{"ok":true,"default":"openclaw","chosen_in_app":true,"gateway":"switching","gateway_at_unix_ms":1796007879145}"#,
            ],
        );
        let socket = dir.join("app.sock");
        let installed =
            json!({"hermes": {"state": "installed"}, "openclaw": {"state": "installed"}});
        let never = |_: &str| false;
        let mut switching = json!({ "engines": installed });
        add_with(&mut switching, &Tasks::Socket(socket.clone()), &never);
        assert_eq!(switching["engines"]["gateway"], "switching");
        assert_eq!(
            switching["engines"]["gateway_at_unix_ms"],
            1_796_007_879_145_u64
        );
        assert!(switching["engines"].get("gateway_reason").is_none());
        let mut ready = json!({ "engines": installed });
        add_with(&mut ready, &Tasks::Socket(socket.clone()), &never);
        assert_eq!(ready["engines"]["gateway"], "ready");
        assert!(ready["engines"].get("gateway_at_unix_ms").is_none());
        let reply = choose(
            &Tasks::Socket(socket.clone()),
            &json!({"engine": "openclaw"}),
            &installed,
        )
        .unwrap();
        assert_eq!(
            reply,
            json!({"default": "openclaw", "chosen_in_app": true, "gateway": "switching",
                "gateway_at_unix_ms": 1_796_007_879_145_u64})
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    /// #9210: while pai-tasks says `switching`, the default not installed
    /// or failed is `failed`/`not_installed`; its gateway unit `failed` in
    /// systemd is `failed`/`gateway_failed`, asked of that agent's unit
    /// only; `ready` never asks systemd; any other word is left out.
    #[test]
    fn a_switch_that_cannot_end_is_said_failed_with_its_reason() {
        let switching = |default: &str| json!({"default": default, "gateway": "switching", "gateway_at_unix_ms": 5});
        let engines =
            |state: &str| json!({"openclaw": {"state": state}, "hermes": {"state": "installed"}});
        let asked = std::cell::RefCell::new(Vec::new());
        let failed = |unit: &str| {
            asked.borrow_mut().push(unit.to_owned());
            unit == "pai-openclaw-gateway.service"
        };
        let never = |_: &str| false;
        for state in ["not_installed", "failed"] {
            assert_eq!(
                Value::Object(gateway_of(&switching("openclaw"), &engines(state), &never)),
                json!({"gateway": "failed", "gateway_reason": "not_installed"}),
                "{state}"
            );
        }
        assert_eq!(
            Value::Object(gateway_of(
                &switching("openclaw"),
                &engines("installed"),
                &failed
            )),
            json!({"gateway": "failed", "gateway_reason": "gateway_failed"})
        );
        assert_eq!(
            Value::Object(gateway_of(
                &switching("hermes"),
                &engines("installed"),
                &failed
            )),
            json!({"gateway": "switching", "gateway_at_unix_ms": 5})
        );
        for state in ["installing", "waiting", "frozen"] {
            assert_eq!(
                gateway_of(&switching("hermes"), &engines(state), &never)["gateway"],
                "switching",
                "{state}"
            );
        }
        assert_eq!(
            *asked.borrow(),
            ["pai-openclaw-gateway.service", "pai-hermes-gateway.service"]
        );
        let ready = json!({"default": "openclaw", "gateway": "ready"});
        assert_eq!(
            Value::Object(gateway_of(&ready, &engines("installed"), &failed)),
            json!({"gateway": "ready"})
        );
        assert_eq!(asked.borrow().len(), 2, "ready asked systemd");
        for said in [json!({"default": "openclaw"}), json!({"gateway": "down"})] {
            assert!(
                gateway_of(&said, &Value::Null, &failed).is_empty(),
                "{said}"
            );
        }
        // Another engine has no unit here: switching, never gateway_failed.
        assert_eq!(
            gateway_of(&switching("codex"), &Value::Null, &|_: &str| true)["gateway"],
            "switching"
        );
    }

    /// #9210 (Fifth's HOLD on #9578): a switch to an agent the lamp has,
    /// its record `absent` (an install from before the records) and its
    /// gateway not started yet, is `switching`, never `not_installed`, as
    /// lamp-update's `engines` tell it.
    #[test]
    fn a_switch_to_an_installed_agent_with_an_absent_record_is_switching() {
        use pai_update::{engines::Engines, hermes_install, openclaw_install};
        let root = tempfile::tempdir().unwrap();
        let records = tempfile::tempdir().unwrap();
        for command in [hermes_install::HERMES, openclaw_install::OPENCLAW] {
            let at = root.path().join(command.trim_start_matches('/'));
            std::fs::create_dir_all(at.parent().unwrap()).unwrap();
            std::fs::write(at, "").unwrap();
        }
        let absent = json!({"install": "absent", "revision": 1, "at_unix_ms": 1});
        for name in [hermes_install::RECORD, pai_update::engines::OPENCLAW_RECORD] {
            std::fs::write(records.path().join(name), absent.to_string()).unwrap();
        }
        assert_eq!(
            hermes_install::record(records.path()).unwrap().install,
            "absent"
        );
        let told = Engines {
            root: root.path().to_owned(),
            hermes_on: true,
            openclaw_on: true,
            ..Engines::default()
        }
        .read(records.path());
        let engines = serde_json::to_value(told).unwrap();
        for default in ["hermes", "openclaw"] {
            assert_eq!(engines[default]["state"], "installed", "{engines}");
            let said = json!({"default": default, "gateway": "switching", "gateway_at_unix_ms": 5});
            assert_eq!(
                Value::Object(gateway_of(&said, &engines, &|_: &str| false)),
                json!({"gateway": "switching", "gateway_at_unix_ms": 5}),
                "{default}"
            );
        }
    }

    /// #6492: the default is put in `engines` when pai-tasks says one,
    /// left out when it says none or cannot be reached, and never added
    /// where there is no `engines`.
    #[test]
    fn the_default_joins_the_engines_only_when_lamp_tasks_says_one() {
        let dir = folder("eds");
        let asked = tasks(
            &dir,
            vec![
                r#"{"ok":true,"default":"openclaw","chosen_in_app":false}"#,
                r#"{"ok":true,"default":null,"chosen_in_app":false}"#,
            ],
        );
        let socket = dir.join("app.sock");
        let engines = || json!({"engines": {"hermes": {"state": "installed"}}});
        let mut status = engines();
        add_to(&mut status, &Tasks::Socket(socket.clone()));
        assert_eq!(status["engines"]["default"], "openclaw");
        assert_eq!(status["engines"]["default_chosen_in_app"], false);
        assert_eq!(
            serde_json::from_str::<Value>(&asked.recv().unwrap()).unwrap(),
            json!({"op": "app_engine_default_state"})
        );
        let mut none = engines();
        add_to(&mut none, &Tasks::Socket(socket.clone()));
        assert_eq!(none, engines());
        let mut unreached = engines();
        add_to(&mut unreached, &Tasks::Socket(dir.join("none.sock")));
        assert_eq!(unreached, engines());
        let mut without = json!({"now": "idle"});
        add_to(&mut without, &Tasks::Socket(socket.clone()));
        assert_eq!(without, json!({"now": "idle"}));
        let _ = std::fs::remove_dir_all(&dir);
    }
}
