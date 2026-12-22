"""Short descriptions for pai command lists and individual help pages."""

DESCRIPTIONS = {
    "": "Build and test robot programs. Start with pai env ls or pai robot ls.",
    "env": "Practice in an environment or build your own",
    "env ls": "List environments and their IDs",
    "env open": "Open an environment or a real robot’s live view",
    "env test": "Run main.py in this working folder for local practice",
    "env replay": "Watch a saved practice run without running main.py again",
    "env submit": "Send your program to the site for an official score",
    "env new": "Create an environment from scratch",
    "env fork": "Make an editable copy of an environment",
    "env check": "Check an environment and run its examples locally",
    "env parts": "List building parts, settings and limits",
    "robot": "Set up and select real or virtual robots",
    "robot ls": "List robots and show which one is selected",
    "robot new": "Create and start a virtual robot",
    "robot add": "Save a real robot by name and host",
    "robot rename": "Change the name you use for a robot",
    "robot use": "Select a robot for future commands and have it nod",
    "robot info": "Show the robot’s model and connection details",
    "robot start": "Start a virtual robot",
    "robot stop": "Stop a virtual robot",
    "robot rm": "Forget a robot and stop it if it is virtual",
    "robot doctor": "Check the connection and suggest fixes",
    "robot forward": "Forward a robot’s connection to a local port",
    "program": "Deploy and manage programs on a robot",
    "program deploy": "Send a Python file or folder to the robot and run it",
    "program ls": "List programs on the robot and their status",
    "program logs": "Show the last 200 lines of a program’s logs",
    "program start": "Start a deployed program",
    "program stop": "Stop a running program",
    "program rm": "Stop a program and remove it from the robot",
    "skill": "Manage robot skills and publish to the Skill Store",
    "skill deploy": "Install a skill folder containing skill.toml on the robot",
    "skill ls": "List skills on the robot",
    "skill rm": "Remove a skill from the robot",
    "skill check": "Check a robot skill or Store package locally",
    "skill publish": "Send a package containing app.json to the Skill Store for review",
    "topic": "Read and publish robot messages",
    "topic ls": "List the robot’s topics",
    "topic sub": "Print messages as they arrive on a topic",
    "topic pub": "Publish one JSON message to a topic",
    "topic hz": "Measure how many messages arrive per second",
    "topic info": "Look up a topic or service in the SDK reference",
    "service": "List and call robot services",
    "service ls": "List the robot’s services",
    "service call": "Send a JSON request to a service and print the response",
    "say": "Speak the supplied text through the robot",
    "move": "Move the robot through a sequence of joint angles",
    "think": "Ask the robot a question or use --slow for a longer task",
    "mcp": "Run an MCP server for a coding agent with read-only access by default",
    "login": "Sign in to robot.autonomous.ai",
    "logout": "Sign out of robot.autonomous.ai and the Skill Store on this computer",
}


# Longer guidance appears only on the relevant command’s help page.
DETAILS = {
    "env open": "Run pai env open dj-club to create a working folder here. Reopening keeps your edits. "
                "Run pai env open live to view the selected real robot. Choose another with --robot NAME.",
    "env fork": "Run pai env fork dj-club my-club to copy FILAMENT into environments/my-club/. "
                "Open the copy with pai env open my-club.",
    "env new": "Run pai env new my-place to create environments/my-place/. "
               "Open it with pai env open my-place.",
    "robot ls": "List real and virtual robots. An asterisk marks the selected robot.",
    "robot use": "Connect to a robot and select it for future commands. The robot nods when it connects.",
    "skill deploy": "Install a skill on a robot from a folder containing skill.toml and SKILL.md. "
                    "To publish a Store package containing app.json, use pai skill publish.",
    "skill check": "Check a robot skill (skill.toml and SKILL.md) before deployment or a Store package "
                   "(app.json or a packed .tar) before publication. Checks run locally, one result per path.",
    "skill publish": "Check a Store package containing app.json and upload it for review. "
                     "If the Store needs you to sign in, follow the email prompt.",
    "move": "Move the robot through a sequence of joint angles. "
            "For a small turn, try pai move '[[0,0,0,0,0],[0,0,5,0,0],[0,0,0,0,0]]' --step-ms 800.",
    "think": "Ask a question for a quick reply. Use --slow to follow a longer task.",
}
