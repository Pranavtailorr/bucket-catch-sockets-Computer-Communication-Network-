# Bucket Catch - CS 35201 Final Project (Sockets)

**By:** Pranav Tailor and Himanshu Shiroya

Client-server version of the bucket catch game, built on the `3-SocketGameInput` starter code.

## Files
| File | Runs on | What it does |
|---|---|---|
| `GameServer.py` | Computer 1 | Shows the game (pygame). One thread for the game, one for the socket server. |
| `GameClient.py` | Computer 2 (Windows/Linux) | Reads keys with the `keyboard` library and sends them to the server. |
| `GameClientMac.py` | Computer 2 (macOS) | Same thing, using `pynput`. |

## Setup
```
pip install pygame keyboard      # Windows / Linux
pip install pygame pynput        # macOS
```

## Running it
1. On the server computer: `python GameServer.py`
   The window shows the IP to connect to (e.g. `192.168.1.25:5000`).
2. On the client computer: `python GameClient.py 192.168.1.25`
   (Mac: `python3 GameClientMac.py 192.168.1.25`)
3. Both computers must be on the same network. If it won't connect, allow Python through the firewall on the server for port 5000.

## Controls (on the client)
- **W A S D** or **arrow keys**: move the bucket
- **R**: restart after game over
- **Q**: quit

## Gameplay
- You have **3 lives**. Missing a normal or golden ball costs a life.
- **Bombs** (black with a red ring and a fuse): don't catch them. Catching one costs a life; letting it fall is safe.
- **Golden balls** (yellow): worth **+3 points**.
- **Best:** your high score is saved in `highscore.txt` next to the server, so it survives restarts.

## How it works
- The client sends one character per key (`w`, `a`, `s`, `d`, `r`, `q`) over TCP about 33 times a second while a key is held.
- The server thread reads each character and records when that key was last received, in shared variables protected by a `threading.Lock`. TCP can join several presses into one packet (like `"aad"`), so the server handles each character separately.
- The game loop treats a key as held if it arrived in the last 100 ms and moves the bucket a few pixels every frame, so movement is smooth. It also spawns objects at random X positions along the top, checks collisions, and updates the score.
- Each game starts with a 3-second countdown so the player can get ready.
- Every 5 catches the level goes up: objects fall faster, spawn more often, and the bucket moves faster.
- The game ends when you run out of lives. Press R to restart.
- If the client disconnects, the server waits for a new one without restarting.

## Rubric checklist
| Task | Where |
|---|---|
| Client-server connection | `ServerThread()` / `client_program()` |
| Client sends key input | `GameClient.py` main loop |
| Server receives client data | `ServerThread()` recv loop |
| Threads for game GUI and server | `ServerThread` thread + `GameLoop` |
| Bucket moves with client keys | `Game.update(held)` |
| Random objects | `FallingObject.__init__` |
| Objects speed up | `Game.fall_speed()` |
| Bucket speeds up | `Game.bucket_speed()` |
| Collision | `obj.rect.colliderect(self.bucket)` |
| Game ends (out of lives) | `Game.lose_life()` |
| Score board | `Game.draw()` |
| Restart | `r` key -> `Game.reset()` |
