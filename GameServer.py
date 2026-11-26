"""
CS 35201 Computer Communication Networks - Final Project
Bucket Catch - SERVER

Built on the 3-SocketGameInput/GameServer.py starter code.

The server displays the game. It runs two threads:
  - ServerThread: accepts the client and receives its key presses
  - Game loop:    pygame window, falling objects, collisions, score

(The game loop runs on the main thread because macOS only allows pygame
windows on the main thread. The network side runs in its own thread.)

Run:  python GameServer.py
"""

import random
import socket
import sys
import threading

import pygame

PORT = 5000

# ---------------- game settings ----------------
SCREEN_WIDTH, SCREEN_HEIGHT = 800, 600
FPS = 60

BUCKET_W, BUCKET_H = 100, 30
OBJ_SIZE = 25

START_FALL_SPEED = 2.0      # pixels per frame at level 1
FALL_SPEED_STEP = 0.4       # added every level
START_BUCKET_STEP = 10      # pixels moved per key message at level 1
BUCKET_STEP_INCREASE = 1.5  # added every level
POINTS_PER_LEVEL = 5        # level goes up every 5 catches
START_SPAWN_MS = 1200       # time between new objects at level 1
MIN_SPAWN_MS = 400

background = (204, 230, 255)
bucketColor = (0, 51, 204)
textColor = (20, 20, 40)
objectColors = [(255, 0, 204), (230, 80, 40), (40, 160, 80)]

# ---------------- shared data between threads ----------------
lock = threading.Lock()
moveX = 0              # movement received from the client, not applied yet
moveY = 0
restartRequested = False
clientConnected = False
clientAddress = ""
playing = True
bucketStep = START_BUCKET_STEP   # set by the game loop, read by the server thread


def get_local_ip():
    """Same trick as the starter code: find this computer's LAN IP."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


HOST_IP = get_local_ip()


# ---------------- network thread ----------------
def ServerThread():
    global moveX, moveY, restartRequested, clientConnected, clientAddress, playing

    server_socket = socket.socket()
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # bind to all interfaces so the other computer can reach us
    server_socket.bind(("0.0.0.0", PORT))
    server_socket.listen(1)
    print(f"Server enabled on {HOST_IP}:{PORT} ...")

    while playing:
        conn, address = server_socket.accept()
        print("Connection from: " + str(address))
        with lock:
            clientConnected = True
            clientAddress = address[0]

        while playing:
            try:
                data = conn.recv(1024).decode()
            except OSError:
                break
            if not data:
                break

            # TCP can join several key presses into one packet ("aaw"),
            # so handle each character instead of comparing the whole string.
            with lock:
                step = bucketStep
                for key in data.lower():
                    if key == 'w':
                        moveY -= step
                    elif key == 's':
                        moveY += step
                    elif key == 'a':
                        moveX -= step
                    elif key == 'd':
                        moveX += step
                    elif key == 'r':
                        restartRequested = True
                    elif key == 'q':
                        print("Client quit")
                        break

            if 'q' in data.lower():
                break

        conn.close()
        print("Client disconnected, waiting for a new connection...")
        with lock:
            clientConnected = False
            clientAddress = ""
            moveX = moveY = 0


# ---------------- game objects ----------------
class FallingObject:
    def __init__(self, speed):
        x = random.randint(0, SCREEN_WIDTH - OBJ_SIZE)   # random spot along the top
        self.rect = pygame.Rect(x, -OBJ_SIZE, OBJ_SIZE, OBJ_SIZE)
        self.y = float(self.rect.y)
        self.speed = speed
        self.color = random.choice(objectColors)

    def update(self):
        self.y += self.speed
        self.rect.y = int(self.y)


class Game:
    def __init__(self):
        self.reset()

    def reset(self):
        self.bucket = pygame.Rect(SCREEN_WIDTH // 2 - BUCKET_W // 2,
                                  SCREEN_HEIGHT - BUCKET_H - 20, BUCKET_W, BUCKET_H)
        self.objects = []
        self.score = 0
        self.level = 1
        self.gameOver = False
        self.lastSpawn = pygame.time.get_ticks()

    def fall_speed(self):
        return START_FALL_SPEED + (self.level - 1) * FALL_SPEED_STEP

    def bucket_step(self):
        return START_BUCKET_STEP + (self.level - 1) * BUCKET_STEP_INCREASE

    def spawn_interval(self):
        return max(MIN_SPAWN_MS, START_SPAWN_MS - (self.level - 1) * 80)

    def update(self, dx, dy):
        if self.gameOver:
            return

        # move the bucket with the client's input, keep it on screen
        self.bucket.x = max(0, min(SCREEN_WIDTH - BUCKET_W, self.bucket.x + dx))
        self.bucket.y = max(SCREEN_HEIGHT // 2, min(SCREEN_HEIGHT - BUCKET_H, self.bucket.y + dy))

        now = pygame.time.get_ticks()
        if now - self.lastSpawn >= self.spawn_interval():
            self.objects.append(FallingObject(self.fall_speed()))
            self.lastSpawn = now

        for obj in self.objects[:]:
            obj.update()
            if obj.rect.colliderect(self.bucket):
                self.objects.remove(obj)
                self.score += 1
                self.level = 1 + self.score // POINTS_PER_LEVEL
            elif obj.rect.bottom >= SCREEN_HEIGHT:
                self.gameOver = True      # first object to hit the bottom ends it
                break

    def draw(self, screen, font, bigFont, connected, address):
        screen.fill(background)
        for obj in self.objects:
            pygame.draw.ellipse(screen, obj.color, obj.rect)
        pygame.draw.rect(screen, bucketColor, self.bucket, border_radius=6)

        screen.blit(font.render(f"Score: {self.score}", True, textColor), (10, 10))
        screen.blit(font.render(f"Level: {self.level}", True, textColor), (10, 40))

        status = f"Client: {address}" if connected else f"Waiting for client on {HOST_IP}:{PORT}"
        s = font.render(status, True, textColor)
        screen.blit(s, (SCREEN_WIDTH - s.get_width() - 10, 10))

        if self.gameOver:
            lines = [(bigFont, "GAME OVER"),
                     (font, f"Final score: {self.score}"),
                     (font, "Press R on the client to play again")]
            y = SCREEN_HEIGHT // 2 - 70
            for f, text in lines:
                surf = f.render(text, True, (200, 0, 60))
                screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, y))
                y += surf.get_height() + 15


def GameLoop():
    global moveX, moveY, restartRequested, playing, bucketStep

    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption('Welcome to CCN games - Bucket Catch')
    fps = pygame.time.Clock()
    font = pygame.font.SysFont(None, 32)
    bigFont = pygame.font.SysFont(None, 80)

    game = Game()

    while playing:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                playing = False

        # take whatever the server thread collected since the last frame
        with lock:
            dx, dy = moveX, moveY
            moveX = moveY = 0
            restart = restartRequested
            restartRequested = False
            connected = clientConnected
            address = clientAddress

        if restart and game.gameOver:
            game.reset()

        if connected:                 # game only runs while a player is connected
            game.update(dx, dy)

        with lock:
            bucketStep = game.bucket_step()   # bucket gets faster each level

        game.draw(screen, font, bigFont, connected, address)
        pygame.display.update()
        fps.tick(FPS)

    pygame.quit()
    sys.exit()


if __name__ == '__main__':
    t2 = threading.Thread(target=ServerThread, daemon=True)
    t2.start()
    GameLoop()
