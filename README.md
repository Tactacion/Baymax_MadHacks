# Baymax_MadHacks

A robot arm that takes voice commands and watches through a webcam. A laptop finds objects in the webcam feed (YOLOv8, MediaPipe, HSV colour masks), sends the frame and the spoken command to Gemini, speaks the reply through Fish Audio TTS and moves the arm.

There are two arm back ends. The `baymax*.py` scripts drive an arm component named `adeept_arm` through the Viam SDK. The demo scripts (`mac_client.py`, `hackathon_demo.py`, `lockedout_demo.py` and others) send JSON over UDP to `pi_server.py` on a Raspberry Pi, which drives a uArm Swift Pro.

![Overview: webcam frames and speech go through detection and a Gemini call on the laptop and come out as a spoken reply and arm commands for one of two arms](docs/figures/overview.svg)

*Figure 1 - one command's path. The frame and the recognised text go to Gemini, the reply is spoken and the action goes to the arm, through the Viam SDK or as UDP packets to the Pi.*

## Setup & Run

The repo has no `requirements.txt` (`install.sh`, `install_pro.sh` and `quickstart.sh` expect one) and pins no versions, so the line below uses the usual pip names for the imports in the code. `google-generativeai`, `SpeechRecognition` and `viam-sdk` are the names the repo's own check scripts use (`test_setup.py`, `start_lockedout_demo.sh`).

```
pip3 install opencv-python numpy Pillow mediapipe ultralytics google-generativeai SpeechRecognition httpx aiohttp viam-sdk scipy filterpy
```

- microphone - `install.sh` installs PortAudio for it: `brew install portaudio` on macOS, `sudo apt-get install -y portaudio19-dev python3-pyaudio` on Linux
- YOLOv8 - `install_pro.sh` installs CPU PyTorch first: `pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cpu`
- on the Pi - `pi_server.py` imports `uarm.wrapper.SwiftAPI`. The repo names two ways to install it: `cd uArm-Python-SDK && sudo python3 setup.py install` (`pi_server.py`) and `pip3 install pyuf-uarm` (`test_uarm_connection.py`, which also imports `serial` from `pyserial`)
- speech playback - `modules/audio.py` calls `afplay` (macOS) and falls back to `mpg123`

Credentials are constants at the top of each script. Set `VIAM_API_KEY`, `VIAM_KEY_ID`, `VIAM_ADDRESS`, `GEMINI_API_KEY`, `FISH_AUDIO_KEY` and `FISH_AUDIO_REF` in the `baymax*.py` script you run. In the UDP scripts set the Pi address (`PI_IP` or `PI_IP_ADDRESS`) and the Gemini and Fish Audio keys. Only these are read from the environment:

- `DISABLE_WAKE_WORD=true` - `baymax_pro.py` then takes every sentence as a command
- `FISH_AUDIO_API_KEY`, `FISH_AUDIO_REF_ID` - Fish Audio key and voice id for `hackathon_demo.py`, `lockedout_demo.py`, `ultimate_grab_demo.py` and the two `test_multi_*` scripts
- `FISH_AUDIO_KEY` in `tests/test_4_fish_audio.py` and `GEMINI_API_KEY` in the self-test at the bottom of `modules/lockedout_brain.py`

Viam arm:

```
python3 baymax_pro.py
DISABLE_WAKE_WORD=true python3 baymax_pro.py
```

uArm, Pi first:

```
python3 pi_server.py        # on the Raspberry Pi, uArm on USB
python3 mac_client.py       # on the laptop
```

Other demos on the laptop, with `pi_server.py` running:

```
python3 hackathon_demo.py
./start_lockedout_demo.sh
python3 hsv_calibrator.py
python3 ultimate_grab_demo.py
```

The laptop scripts open an OpenCV window with the camera feed and its overlays and print what they hear and decide. `q` in the window quits. Run them from the repo root, because the `modules` imports, `hsv_calibration.json` and the CSV logs all use paths relative to it.

The commands come from `install.sh`, `install_pro.sh`, `test_wake_word.sh`, `test_telekinetic.py`, `start_lockedout_demo.sh` and the usage text inside the scripts. They were not re-run for this write-up.

## How It Works

### One voice command

This is `baymax_pro.py`. The other scripts follow the same loop with a different prompt and action list.

1. `AudioSystem` listens on a background thread - `listen(timeout=2, phrase_time_limit=5)`, then Google speech recognition (`recognize_google`), and the text goes on a queue
2. `process_command()` looks for a wake word (`veronica`, `hey max`, `baymax`, `hey robot`, `robot`, `max`) and strips it. The robot stays awake for 30 s after the last command
3. the newest frame and the YOLO class names go to `gemini-2.5-flash` with a prompt that asks for JSON only (`thought`, `objects_detected`, `target_object`, `target_coordinates`, `confidence`, `reply`, `action`)
4. two things then run in parallel (`asyncio.gather`): `reply` goes to Fish Audio (`POST https://api.fish.audio/v1/tts`) and the mp3 is played with the microphone paused, and `action` is executed
5. `action` is a preset pose (`WAKE_UP`, `LOOK_LEFT`, `LOOK_RIGHT`, `HOME`) or `TRACK_OBJECT` / `REACH_OBJECT`. Those two only run when `confidence >= 0.4`. The first target is the pixel Gemini returned, after that the arm follows the YOLO box of that class

Typed lines on stdin are handled the same way as speech (`quit`, `exit` or `q` stops). If Gemini's answer is not valid JSON the brain returns `action: NONE` and a fallback sentence.

Everything runs as asyncio tasks in one process (`asyncio.gather` in `run()`): display, YOLO detection (in a worker thread, 60 ms sleep between runs), tracking (16 ms), robot update (16 ms), input and the wake-word timeout.

### Vision

- `modules/intelligent_vision.py` - a capture thread keeps only the newest frame, so frames are dropped, not queued. YOLOv8x (`yolov8x.pt`) runs with `device='cpu'` on the frame resized to 640x640 (1280x1280 for frames wider than 640), at most 10 boxes. MediaPipe Pose is optional, and its nose landmark is used as the person's position
- `modules/vision.py` - used by `baymax.py` only: MediaPipe face detection (`FRIEND`) and the largest blue HSV blob (`TARGET`)
- colour objects in the UDP demos - HSV mask, morphological close and open, largest contour, centroid from image moments. Most scripts use hue 35-85 for green and 90-140 for blue (`mac_client.py` uses 100-130). `hsv_calibrator.py` writes new ranges to `hsv_calibration.json`, which `ultimate_grab_demo.py` loads
- `modules/hand_detector.py` - a wave is at least 2 direction changes of the hand centre over the last 15 frames with more than 50 px of horizontal range, 2 s cooldown

### From a pixel to an arm move (Viam)

![How the Viam arm follows a target: each target pixel is converted to metres, then every update takes a speed-limited step, solves inverse kinematics and sends joint angles](docs/figures/how-it-works.svg)

*Figure 2 - `RobotController.update()` does not jump to the target. Each call moves the commanded point at most 0.4 m/s x dt, solves IK for it and sends the angles without waiting for the arm.*

`pixel_to_position()` uses a fixed camera model: camera 500 mm above the arm base, `pixel_to_mm=1.25`, both offsets 0. For the 100 mm target height the scale is divided by (500 - 100) / 500, so one pixel is about 1.56 mm. The image centre maps to the base, image down is robot +x, image right is robot -y.

`update()` runs on every tick (`baymax_pro.py` sleeps 16 ms between calls). IK is the closed-form 2-link solution in `modules/kinematics.py` with a fixed `wrist_angle=np.pi/2`. If IK raises `ValueError` (unreachable) that tick's point is dropped and the commanded position stays where it was. With the link lengths in `kinematics.py` (its comment says they are the SO-ARM100's) and this camera model, pixels more than about 164 px from the centre of a 640x480 frame are outside the IK reach (worked out from the constants, not measured).

If the Viam connection fails at startup the script keeps running and only the red arm overlay in the window moves.

### UDP protocol (uArm)

`pi_server.py` binds UDP port 5005 and handles one JSON packet at a time.

| `cmd` | fields | what the Pi does |
| --- | --- | --- |
| `MOVE` | `x`, `y`, `z` in mm | clamps to x 120-280, y -150..150, z 0-150, then `set_position(..., speed=100000, wait=False)` |
| `GRAB` | none | `set_gripper(catch=True)`, then sleeps 2 s |
| `RELEASE` | none | `set_gripper(catch=False)`, then sleeps 1 s |
| `WAKE` | none | `reset(wait=True)` to the home position |
| `ROTATE` | `angle` | base servo to `90 + angle`, angle clamped to -150..150 |
| `GET_POSITION` | none | replies `{"type": "POSITION", "x": .., "y": .., "z": ..}` to the sender |

`mac_client.py`, `hackathon_demo.py` and the `test_*` scripts stretch the frame over the workspace with `np.interp`: screen x -> robot y (150 to -150 mm), screen y -> robot x (280 to 120 mm), z fixed per action. `ultimate_grab_demo.py` and `production_grab_track.py` use a mm-per-pixel scale instead.

### Locked-out demo

`lockedout_demo.py` plays one scripted scenario: the caller is locked out, Baymax is inside.

1. `SPACE` starts a simulated incoming call (3 rings, auto-answer) and Baymax greets
2. a sentence containing a phrase like `locked out` or `open door` starts the rescue directly. Anything else goes to `gemini-2.0-flash-exp`, and a reply containing `unlock` or `help` starts it too
3. `create_unlock_sequence()` is a fixed list of six steps: speak, `thinking` gesture, speak, `wave` gesture, wait, speak. Gestures are waypoint lists from `modules/gestures.py` sent as `MOVE` packets
4. `DoorController` switches the on-screen door to unlocked once the wave step has run

## What's In The Repo

Viam arm:

- `baymax.py` - the basic loop: face and blue-object detection, Gemini picks a preset pose or `TRACK_FACE` / `TRACK_TARGET`
- `baymax_pro.py` - YOLOv8, Gemini with pixel targets, continuous tracking, one row per tracked command in `baymax_movements.csv` (rewritten on every start)
- `baymax_demo.py` - same code as `baymax_pro.py`, started by `start_demo.sh`
- `baymax_sim.py` - same loop with `HybridBrain`, which picks a social or a technical prompt by keyword. No wake word. Logs to `sim_movements.csv`
- `calibration_mode.py` - put an object on 5 on-screen targets and read the pixel error for each
- `adeept_5dof.urdf`, `validate_urdf.py` - a 5-joint URDF and a structure check for it

uArm over UDP:

- `pi_server.py` - the server on the Pi
- `mac_client.py` - follows a blue object at 30 Hz and asks Gemini every 5 s whether to grab or release. `g`, `r` and `w` send `GRAB`, `RELEASE` and `WAKE` by hand
- `hackathon_demo.py` - voice conversation (`SPACE` turns listening on), 10 scripted gestures, grab green or blue, follow a person (1920x1080 capture)
- `lockedout_demo.py`, `start_lockedout_demo.sh` - the scenario above
- `ultimate_grab_demo.py` - `SPACE` runs a state machine that picks up the green object, then the blue one. `t` toggles following a person found by YOLO
- `hsv_calibrator.py` - trackbars for the green and blue HSV ranges, saved to `hsv_calibration.json`
- `production_grab_track.py` - the same grab sequence with an RRT* path planner and Kalman-filtered tracking
- `test_robot_tracking*.py`, `test_multi_*.py`, `test_360_tracking.py`, `test_wave_coords.py`, `quick_wave_test.py`, `test_gripper_only.py` - manual hardware test scripts. `test_robot_tracking*.py` and `test_multi_*.py` write a timestamped CSV

`modules/`:

- `audio.py` - microphone thread and Fish Audio TTS
- `brain.py`, `intelligent_brain.py`, `social_brain.py`, `demo_brain.py`, `lockedout_brain.py` - one Gemini prompt each
- `vision.py`, `intelligent_vision.py`, `hand_detector.py` - detection
- `robot_control.py`, `kinematics.py`, `coordinate_transform.py` - Viam controller, IK / FK, pixel to metres
- `gestures.py` - 10 gestures as lists of `(x, y, z, seconds)` waypoints
- `door_controller.py` - simulated door and video call

Checks:

- `tests/test_1_webcam.py` to `tests/test_7_performance.py` - manual checks for camera, Gemini, Viam, Fish Audio, integration, vision and frame rate. `run_all_tests.py` runs the first five
- `test_setup.py`, `test_telekinetic.py`, `test_viam.py`, `test_viam_connection.py`, `test_uarm_connection.py`, `diagnose_uarm.sh` - dependency and connection checks

The only files the scripts write are CSV logs in the working directory, `hsv_calibration.json`, snapshots from `tests/test_1_webcam.py` and a temporary mp3 for speech. `.gitignore` keeps `*.csv`, `*.pt`, `*.mp3` and images out of the repo.

## Example

![Worked example: a blue object at pixel (480, 120) in a 640x480 frame becomes a MOVE packet with x = 240, y = -75, z = 100 for the uArm](docs/figures/example.svg)

*Figure 3 - illustrative, worked by hand from `update_position()` in `mac_client.py` (the project was not run). The workspace is drawn as the camera sees it, so the top of the frame is the far end of the reach.*

For a blue object at pixel (480, 120): y = 150 - 300 x 480/640 = -75 and x = 280 - 160 x 120/480 = 240. z is the fixed hover height, 100 mm. The frame centre (320, 240) lands on (200, 0, 100).

## Optimizations Worth Doing Next (not done here)

- `production_grab_track.py` `run()` and `track_person()` - in tracking mode YOLOv8x runs twice per loop pass, once in `track_person()` and again in `run()` to draw the box. Returning the detections from `track_person()` halves the inference per pass. Not done because each call reads `get_latest_frame()` on its own, so the two can see different frames and the drawn box would change
- `modules/intelligent_vision.py` `IntelligentVision.__init__()` - loads `yolov8x.pt` for every caller, and `hackathon_demo.py`, `lockedout_demo.py`, `test_360_tracking.py` and `test_multi_object_grab_person_tracking.py` do not call `detect_objects()`. Loading the model on the first `detect_objects()` call skips it for those four. The catch is that the first detection then pays for the load in the middle of a run
- `modules/robot_control.py` `update()` - starts a new `move_to_joint_positions` task on every tick without checking whether the last one finished, so slow Viam calls can pile up. Keep one task in flight and skip the send while it is running: 1 pending call instead of an unbounded number. Motion gets coarser when calls are slow, and it needs the arm to tune
- `modules/audio.py` `_listen_loop()` - builds a `ThreadPoolExecutor` per utterance, and leaving its `with` block waits for the worker, so `future.result(timeout=8.0)` does not cut a slow `recognize_google` call short. One executor created in `__init__` makes the timeout take effect. A hung request then keeps a worker busy until it returns
- `mac_client.py` `Voice.speak()` - opens a new `aiohttp.ClientSession` for every sentence, so every TTS call sets up a new connection. One session kept on the object reuses it. It has to be closed on shutdown, and `cleanup()` is not async today
- `hackathon_demo.py` `find_colored_object()` (same pattern in `ultimate_grab_demo.py` and the `test_multi_*` scripts) - the whole frame is converted BGR -> HSV once per colour, so twice per frame at 1920x1080. Convert once and build both masks from it. The first call draws its contour on the frame before the second one converts it, so the second mask can change slightly

## Issues & Special Notes

- keys and the Pi address are constants inside the scripts (`PI_IP` / `PI_IP_ADDRESS` in 14 of them). `.env.template` lists the key names, but no script loads a `.env` file
- `install.sh`, `install_pro.sh` and `quickstart.sh` install from a `requirements.txt` that is not in the repo. `quickstart.sh`, `test_setup.py` and `run_all_tests.py` refer to a `main.py` that is not in the repo either
- `run_production.sh` and the default path in `validate_urdf.py` are absolute paths on another machine (pass the URDF path as the first argument instead)
- `baymax_sim.py` connects to the Viam arm the same way `baymax_pro.py` does and moves it when the connection works (its `SimulatedRobot` class is not used)
- the door and the video call in the locked-out demo are simulated (`modules/door_controller.py`). The door unlocks when the robot's wave step has run. The webcam wave detector only draws its result on screen
- `hsv_calibrator.py` overwrites the committed `hsv_calibration.json` when `g`, `b` or `s` is pressed
- UDP commands are fire-and-forget. Only `GET_POSITION` gets a reply, and `pi_server.py` handles one packet at a time, so a `MOVE` waits behind a `GRAB` (2 s) or a `WAKE`
- the scripts under `tests/` and `test_viam*.py` are manual checks, not unit tests. `tests/test_3_viam_robot.py`, `tests/test_5_integration.py`, `test_viam.py` and `test_viam_connection.py` move the arm

## Requirements

- Python 3.9 or newer (the code calls `asyncio.to_thread`)
- a webcam and a microphone
- API keys for Gemini and Fish Audio. `ultimate_grab_demo.py` falls back to the macOS `say` command without a Fish Audio key
- YOLOv8x weights (`yolov8x.pt`), which are not in the repo
- Viam scripts - Viam credentials and a machine with an arm component named `adeept_arm`
- uArm scripts - a Raspberry Pi with a uArm Swift Pro on USB, reachable from the laptop over the network

A hackathon project with two arm back ends, and several iterations of the same scripts kept side by side (`baymax.py` and `baymax_pro.py`, `test_robot_tracking.py` and its `_improved` and `_advanced` versions). `install_pro.sh` points at `baymax_pro.py` for the Viam arm, and `test_telekinetic.py` points at `pi_server.py` plus `mac_client.py` for the uArm.
