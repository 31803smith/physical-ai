# CLI and SDK names

<!-- Generated from sdk/names.json by sdk/check_names.py --write -->

Use a running robot. A name selects one connection without changing the default. In JavaScript, `robot` is the result of `await pai.connect()`.

| CLI | Python | JavaScript | Notes |
|---|---|---|---|
| `pai robot ls` | `pai.robot.ls()` | `await pai.robot.ls()` | Node uses the installed CLI. |
| `pai robot new` | `pai.robot.new("lamp", "my-lamp")` | `await pai.robot.new("lamp", "my-lamp")` | Node uses the installed CLI. |
| `pai robot use` | `pai.robot.use(name)` | `await pai.robot.use(name)` | Node uses the installed CLI. |
| `pai robot info` | `pai.robot.info(name)` | `await pai.robot.info(name)` | Node uses the installed CLI. |
| `pai program deploy` | `pai.program.deploy(path)` | `await pai.program.deploy(path)` | Node uses the Python SDK to read local files. |
| `pai program ls` | `pai.program.ls()` | `await pai.program.ls()` | Use the connected robot. |
| `pai program logs` | `pai.program.logs(name)` | `pai.program.logs(name)` | Iterate over the returned lines. In JavaScript use for await. |
| `pai program start` | `pai.program.start(name)` | `await pai.program.start(name)` | Use the connected robot. |
| `pai program stop` | `pai.program.stop(name)` | `await pai.program.stop(name)` | Use the connected robot. |
| `pai program rm` | `pai.program.rm(name)` | `await pai.program.rm(name)` | Use the connected robot. |
| `pai skill deploy` | `pai.skill.deploy(path)` | `await pai.skill.deploy(path)` | Node uses the Python SDK to read local files. |
| `pai skill ls` | `pai.skill.ls()` | `await pai.skill.ls()` | Use the connected robot. |
| `pai skill rm` | `pai.skill.rm(name)` | `await pai.skill.rm(name)` | Use the connected robot. |
| `pai skill check` | `pai.skill.check(path)` | `await pai.skill.check(path)` | The CLI checks a Store package locally. The SDK sends a robot skill folder to the connected robot for validation. |
| `pai say` | `pai.say(text)` | `await pai.say(text)` |  |
| `pai move` | `pai.move(frames)` | `await pai.move(frames)` |  |
| `pai think` | `pai.think_fast(prompt)` | — | In JavaScript call the `think/fast` service. |
| `pai think --slow` | `pai.think_slow(task)` | — | In JavaScript use the `think/slow` service and `think/slow/events` topic. |
| — | `pai.gesture(name)` | `await pai.gesture(name)` | Direct SDK control. The CLI exposes the underlying topic or service. |
| — | `pai.light(colour, level)` | `await pai.light(colour, level)` | Direct SDK control. The CLI exposes the underlying topic or service. |
| — | `pai.connect("my-lamp")` | `await pai.connect("my-lamp")` | Use --robot NAME in the CLI. Browsers connect by address. |
| `pai topic ls` | `pai.topics()` | `robot.topics()` | Connection methods use the robot returned by connect. |
| `pai topic sub` | `pai.subscribe(topic, fn)` | `robot.subscribe(topic, fn)` | Connection methods use the robot returned by connect. |
| `pai topic pub` | `pai.publish(topic, msg)` | `robot.publish(topic, msg)` | Connection methods use the robot returned by connect. |
| `pai service ls` | `pai.services()` | `robot.services()` | Connection methods use the robot returned by connect. |
| `pai service call` | `pai.call(service, request)` | `await robot.call(service, request)` | Connection methods use the robot returned by connect. |
| — | `pai.latest(topic)` | `await robot.latest(topic)` | SDK connection operation. |
| — | `pai.listen(topic)` | `robot.listen(topic)` | SDK connection operation. |
| — | `pai.close()` | `robot.close()` | SDK connection operation. |
| `pai env test` | `pai.env.test()` | — | Python working folders. Use the CLI from Node. |
| `pai env submit` | `pai.env.submit()` | — | Python working folders. Use the CLI from Node. |
| `pai env ls` | — | — | Environment setup and inspection use the CLI. |
| `pai env open` | — | — | Environment setup and inspection use the CLI. |
| `pai env replay` | — | — | Environment setup and inspection use the CLI. |
| `pai env parts` | — | — | Environment setup and inspection use the CLI. |
| `pai env new` | — | — | Environment setup and inspection use the CLI. |
| `pai env fork` | — | — | Environment setup and inspection use the CLI. |
| `pai env check` | — | — | Environment setup and inspection use the CLI. |
| `pai robot add` | — | — | Manage these registry and connection settings in the CLI. |
| `pai robot rename` | — | — | Manage these registry and connection settings in the CLI. |
| `pai robot start` | — | — | Manage these registry and connection settings in the CLI. |
| `pai robot stop` | — | — | Manage these registry and connection settings in the CLI. |
| `pai robot rm` | — | — | Manage these registry and connection settings in the CLI. |
| `pai robot doctor` | — | — | Manage these registry and connection settings in the CLI. |
| `pai robot forward` | — | — | Manage these registry and connection settings in the CLI. |
| `pai topic hz` | — | — | Inspect topic metadata or rates in the CLI. |
| `pai topic info` | — | — | Inspect topic metadata or rates in the CLI. |
| `pai skill publish` | — | — | Interactive Store publishing uses the CLI. |
| `pai login` | — | — | Account and agent setup use the CLI. |
| `pai logout` | — | — | Account and agent setup use the CLI. |
| `pai mcp` | — | — | Account and agent setup use the CLI. |
| — | `pai.features()` | — | Python runtime helper. |
| — | `pai.flush()` | — | Python runtime helper. |
| — | `pai.move_counts(frames)` | — | Python runtime helper. |
| — | `pai.now()` | — | Python runtime helper. |
| — | `pai.sleep(seconds)` | — | Python runtime helper. |
| — | `pai.thumbnail(image)` | — | Python runtime helper. |
| — | `pai.deployed()` | — | Python runtime helper. |
| — | `pai.run(main)` | — | Python runtime helper. |
| — | — | `pai.theRobot()` | JavaScript runtime helper. |
| — | — | `pai.topicProblem(name)` | JavaScript runtime helper. |

## Migration

Both Python spellings work without warnings. Existing wire topic and service names stay unchanged.

| Previous | Current |
|---|---|
| `pai.apps` | `pai.program.ls` |
| `pai.deploy` | `pai.program.deploy` |
| `pai.logs` | `pai.program.logs` |
| `pai.start_app` | `pai.program.start` |
| `pai.stop_app` | `pai.program.stop` |
| `pai.remove_app` | `pai.program.rm` |
| `pai.skills.check_skill` | `pai.skill.check` |
| `pai.skills.push_skill` | `pai.skill.deploy` |
| `pai.skills.list_skills` | `pai.skill.ls` |
| `pai.skills.remove_skill` | `pai.skill.rm` |
