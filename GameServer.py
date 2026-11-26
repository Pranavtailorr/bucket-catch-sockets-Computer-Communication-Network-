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
import time

import pygame

PORT = 5000

# ---------------- game settings ----------------
SCREEN_WIDTH, SCREEN_HEIGHT = 800, 600
FPS = 60

BUCKET_W, BUCKET_H = 100, 30
OBJ_SIZE = 25

START_FALL_SPEED = 2.0      # pixels per frame at level 1
FALL_SPEED_STEP = 0.4       # added every level
START_BUCKET_SPEED = 6.0    # pixels per frame at level 1
BUCKET_SPEED_STEP = 0.8     # added every level
KEY_HOLD_TIME = 0.1         # a key counts as held for 100 ms after its last message
COUNTDOWN_MS = 3000         # 3-2-1 before objects start falling
POINTS_PER_LEVEL = 5        # level goes up every 5 catches
START_SPAWN_MS = 1200       # time between new objects at level 1
MIN_SPAWN_MS = 400

background = (204, 230, 255)
bucketColor = (0, 51, 204)
textColor = (20, 20, 40)
objectColors = [(255, 0, 204), (230, 80, 40), (40, 160, 80)]

# ---------------- shared data between threads ----------------
lock = threading.Lock()
lastPress = {'w': 0.0, 'a': 0.0, 's': 0.0, 'd': 0.0}   # when each key was last received
restartRequested = False
clientConnected = False
clientAddress = ""
playing = True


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
    global restartRequested, clientConnected, clientAddress, playing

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
            # The client keeps sending a key while it is held down, so we just
            # remember when each key was last seen. The game loop treats a key
            # as held if it arrived in the last 100 ms, which gives smooth movement.
            now = time.monotonic()
            with lock:
                for key in data.lower():
                    if key in lastPress:
                        lastPress[key] = now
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
            for k in lastPress:
                lastPress[k] = 0.0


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
        self.startTime = pygame.time.get_ticks()   # countdown starts now
        self.lastSpawn = self.startTime + COUNTDOWN_MS

    def counting_down(self):
        return pygame.time.get_ticks() - self.startTime < COUNTDOWN_MS

    def fall_speed(self):
        return START_FALL_SPEED + (self.level - 1) * FALL_SPEED_STEP

    def bucket_speed(self):
        return START_BUCKET_SPEED + (self.level - 1) * BUCKET_SPEED_STEP

    def spawn_interval(self):
        return max(MIN_SPAWN_MS, START_SPAWN_MS - (self.level - 1) * 80)

    def update(self, held):
        if self.gameOver:
            return

        # move the bucket with the client's input, keep it on screen
        speed = self.bucket_speed()
        dx = (held['d'] - held['a']) * speed
        dy = (held['s'] - held['w']) * speed
        self.bucket.x = max(0, min(SCREEN_WIDTH - BUCKET_W, round(self.bucket.x + dx)))
        self.bucket.y = max(SCREEN_HEIGHT // 2, min(SCREEN_HEIGHT - BUCKET_H, round(self.bucket.y + dy)))

        if self.counting_down():
            return    # player can line up the bucket, nothing falls yet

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
        # bucket shape: wider at the top, with a rim
        b = self.bucket
        pygame.draw.polygon(screen, bucketColor, [(b.left, b.top), (b.right, b.top),
                                                  (b.right - 12, b.bottom), (b.left + 12, b.bottom)])
        pygame.draw.rect(screen, (0, 30, 140), (b.left - 4, b.top - 4, b.width + 8, 8), border_radius=4)

        screen.blit(font.render(f"Score: {self.score}", True, textColor), (10, 10))
        screen.blit(font.render(f"Level: {self.level}", True, textColor), (10, 40))

        status = f"Client: {address}" if connected else f"Waiting for client on {HOST_IP}:{PORT}"
        s = font.render(status, True, textColor)
        screen.blit(s, (SCREEN_WIDTH - s.get_width() - 10, 10))

        if connected and self.counting_down() and not self.gameOver:
            left = (COUNTDOWN_MS - (pygame.time.get_ticks() - self.startTime)) // 1000 + 1
            surf = bigFont.render(str(left), True, bucketColor)
            screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, SCREEN_HEIGHT // 2 - 60))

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
    global restartRequested, playing

    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption('Welcome to CCN games - Bucket Catch')
    fps = pygame.time.Clock()
    font = pygame.font.SysFont(None, 32)
    bigFont = pygame.font.SysFont(None, 80)

    game = Game()
    wasConnected = False

    while playing:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                playing = False

        # take whatever the server thread collected since the last frame
        now = time.monotonic()
        with lock:
            held = {k: (now - t) < KEY_HOLD_TIME for k, t in lastPress.items()}
            restart = restartRequested
            restartRequested = False
            connected = clientConnected
            address = clientAddress

        if restart and game.gameOver:
            game.reset()

        if connected and not wasConnected:
            game.reset()              # fresh game with a countdown when a player joins
        wasConnected = connected

        if connected:                 # game only runs while a player is connected
            game.update(held)

        game.draw(screen, font, bigFont, connected, address)
        pygame.display.update()
        fps.tick(FPS)

    pygame.quit()
    sys.exit()


if __name__ == '__main__':
    t2 = threading.Thread(target=ServerThread, daemon=True)
    t2.start()
    GameLoop()