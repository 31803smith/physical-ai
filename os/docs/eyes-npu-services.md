# Camera and inference services

The eyes' who socket is gone: its callers ask `eyes/who` and `eyes/known` (#10152).
Each row gives the service, the type stem under `pai_msgs/`, the kernel
unit and user allowed to call, and the JSON body inside a service request.

| Service | Stem | Caller | Body |
|---|---|---|---|
| eyes/who | EyesWho | pai-voice.service as root; pai-cloud, pai-skills and pai-bridge as pai; root by hand | any ask that was a who socket line, each from the parts that ask it |
| eyes/known | EyesKnown | pai-voice.service as root; pai-skills as pai; root by hand | `{"known_wait":REV}` alone |
| eyes/photo | EyesPhoto | pai-cloud.service as pai | `{"part":{"at":N,"of":TOTAL,"data":BASE64}}`, `{"remember":NAME}` or `{"cancel":true}` (eyes.md, "A face from a photo") |
| eyes/permit | EyesPermit | pai-voice.service as root | `{"camera":true}`, `{"camera":false}` or `{"allowed":false,"close_receipt":7}` |
| npu/app | NpuApp | pai-control.service as pai | `{"op":"status"}`, `{"op":"pose","client":"app"}` with the JPEG attached, or `{"op":"pose","client":"app","image":REF}` |
| npu/look | NpuLook | pai-eyes.service as pai | a look's `faces`, `mesh` or `print` line, the gaze's `gaze` or `gaze_mesh` line, or the hands' `palm` or `hand` line, with its bytes attached, or `{"op":"faces","image":REF}` |
| npu/asd | NpuAsd | pai-eyes.service as pai | Light-ASD's `asd_visual` or `asd_audio` line with its bytes attached |
| npu/body | NpuBody | pai-eyes.service as pai | `pose`, the 192×192 picture attached |
| npu/expression | NpuExpression | pai-eyes.service as pai | the expression read's `expression` line, the near face's 224×224 crop attached |
| npu/activity | NpuActivity | pai-eyes.service as pai | the activity read's `activity` line, its 256×256 picture attached |

With the eyes bus enabled, the private who service runs when the identity
socket does, and answers every ask the socket does, each taken only from
the parts that ask it (eyes.md, "Who is asked on the bus"); the waits for
who is known have their own service, eyes/known, so a part's asks never
queue behind its wait, and a reader learns the eyes stopped only at a
wait's 1.5 second bound. A directed reply
to `{"who":true}` gives who and likeness for a match under three seconds old
while permitted, otherwise `{"who":null}`. The public receipt carries no
identity.
A permit renews the same 1.5 second hold as `voice/camera_permit`. Give each renewal a
fresh call_id and reuse it only for a retry. A delayed grant cannot reopen
a newer close. Acceptance only queues a close receipt. Wait for the existing
camera closed notification to confirm shutdown.

`npu/app`, `npu/look`, `npu/asd`, `npu/body`, `npu/expression` and
`npu/activity` are private calls (bus.md, "Private
calls"): a request reaches only pai-npu and its reply only the caller,
which takes it only from `pai-npu.service` as `pai`. pai-control's
`pose` attaches the app's JPEG, and the eyes' asks attach their picture,
crop, aligned face, second of crops or MFCCs, or body input, the tensors
coming back attached (bus.md, "Attachments"). pai-npu has no socket of its own
(#10152). Each reply's body is pai-npu's answer: `ok` true, or false with
its `code`. The calls have names of their own:
released builds serve `npu/infer` and `npu/faces` public (#10823), and
the bus refuses a public server on a call made private, so a private
`npu/infer` or `npu/faces` would keep a released lamp-npu from starting
after a rollback (lamp-9e5f, 17 Dec). This build serves neither; their
by-reference asks are on `npu/app` and `npu/look`. pai-npu declares each
call on its own: one the bus refuses is said, tried again every 10 s,
and the others serve meanwhile.

When the NPU serves, REF is, for example,
`{"topic":"camera/image","boot":"0123456789abcdef","seq":42}`. Copy all
three fields from one live header. The eyes add a lowercase sha256 hex
digest of the JPEG to ImageRef. The NPU has read-only access to the whole
camera folder and reads only the fixed camera.jpg. A missing digest, replaced
file, stale sequence or closed camera requires a fresh reference. A request
that references a frame cannot also supply a file path, bytes or a crop. Privacy and thermal limits still
apply. Pose answers as `npu.md` says, `ok` true or false with its code. A
referenced `faces` runs only with the detector served and returns `ok`
true with score and x, y, width, height per box on the 320 by 256 detector
canvas.
