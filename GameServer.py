import os
import random
import socket
import sys
import threading
import time

import pygame

PORT = 5000  # initiate port no above 1024

SCREEN_WIDTH, SCREEN_HEIGHT = 800, 600
FPS = 60

BUCKET_W, BUCKET_H = 100, 30
OBJ_SIZE = 28

START_FALL_SPEED = 2.0
FALL_SPEED_STEP = 0.4
START_BUCKET_SPEED = 6.0
BUCKET_SPEED_STEP = 0.8
KEY_HOLD_TIME = 0.1
COUNTDOWN_MS = 3000
POINTS_PER_LEVEL = 5
START_SPAWN_MS = 1200
MIN_SPAWN_MS = 400
START_LIVES = 3
BOMB_CHANCE = 0.15
GOLD_CHANCE = 0.08
GOLD_POINTS = 3
HIGHSCORE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscore.txt")

skyTop = (24, 40, 82)
skyBottom = (120, 170, 230)
textColor = (245, 248, 255)
mutedText = (190, 205, 235)
panelColor = (10, 20, 45, 150)
bucketLight = (70, 140, 255)
bucketDark = (20, 60, 170)
rimColor = (230, 240, 255)
objectColors = [(255, 70, 160), (255, 120, 60), (60, 210, 120), (90, 170, 255), (180, 110, 255)]
bombColor = (35, 35, 45)
goldColor = (255, 200, 40)
heartColor = (255, 70, 90)

lock = threading.Lock()
lastPress = {'w': 0.0, 'a': 0.0, 's': 0.0, 'd': 0.0}
restartRequested = False
clientConnected = False
clientAddress = ""
playing = True


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


HOST_IP = get_local_ip()


def load_high_score():
    try:
        with open(HIGHSCORE_FILE) as f:
            return int(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def save_high_score(score):
    try:
        with open(HIGHSCORE_FILE, "w") as f:
            f.write(str(score))
    except OSError:
        pass


def ServerThread():
    global restartRequested, clientConnected, clientAddress, playing

    server_socket = socket.socket()  # get instance
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # look closely. The bind() function takes tuple as argument
    server_socket.bind(("0.0.0.0", PORT))  # bind host address and port together
    # configure how many client the server can listen simultaneously
    server_socket.listen(1)
    print(f"Server enabled on {HOST_IP}:{PORT} ...")

    while playing:
        conn, address = server_socket.accept()  # accept new connection
        print("Connection from: " + str(address))
        with lock:
            clientConnected = True
            clientAddress = address[0]

        while playing:
            try:
                data = conn.recv(1024).decode()  # receive data stream. it won't accept data packet greater than 1024 bytes
            except OSError:
                break
            if not data:
                # if data is not received break
                break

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

        conn.close()  # close the connection
        print("Client disconnected, waiting for a new connection...")
        with lock:
            clientConnected = False
            clientAddress = ""
            for k in lastPress:
                lastPress[k] = 0.0


def lerp_color(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(color, amount):
    return tuple(max(0, min(255, int(c * amount))) for c in color)


def make_background():
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    for y in range(SCREEN_HEIGHT):
        pygame.draw.line(surf, lerp_color(skyTop, skyBottom, y / SCREEN_HEIGHT), (0, y), (SCREEN_WIDTH, y))
    rng = random.Random(7)
    for _ in range(60):
        x, y = rng.randint(0, SCREEN_WIDTH), rng.randint(0, SCREEN_HEIGHT // 2)
        b = rng.randint(150, 255)
        surf.set_at((x, y), (b, b, b))
    for cx, cy, w, alpha in [(150, 200, 120, 18), (580, 150, 150, 14), (700, 330, 100, 20)]:
        cloud = pygame.Surface((w * 2, w), pygame.SRCALPHA)
        for dx, dy, r in [(w // 2, w // 2, w // 4), (w - 10, w // 2 - 12, w // 3), (w + w // 2 - 20, w // 2, w // 4)]:
            pygame.draw.circle(cloud, (255, 255, 255), (dx, dy + 8), r)
        pygame.draw.rect(cloud, (255, 255, 255), (w // 2, w // 2, w - 20, w // 4 + 8))
        cloud.set_alpha(alpha)
        surf.blit(cloud, (cx - w, cy - w // 2))
    pygame.draw.rect(surf, (20, 35, 70), (0, SCREEN_HEIGHT - 6, SCREEN_WIDTH, 6))
    return surf


def make_glow(radius, color):
    glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for r in range(radius, 0, -2):
        alpha = int(70 * (1 - r / radius) ** 2)
        pygame.draw.circle(glow, (*color, alpha), (radius, radius), r)
    return glow


def draw_heart(screen, x, y, size, color):
    r = size // 4
    pygame.draw.circle(screen, color, (x + r, y + r), r)
    pygame.draw.circle(screen, color, (x + 3 * r, y + r), r)
    pygame.draw.polygon(screen, color, [(x, y + r + 1), (x + size, y + r + 1), (x + size // 2, y + size)])


class Particle:
    def __init__(self, x, y, color, speed=4.0, life=0.6):
        angle = random.uniform(0, 6.283)
        v = random.uniform(1.0, speed)
        self.x, self.y = x, y
        self.vx, self.vy = v * pygame.math.Vector2(1, 0).rotate_rad(angle)
        self.vy -= 1.5
        self.color = color
        self.life = self.maxLife = life * random.uniform(0.7, 1.2)
        self.size = random.randint(2, 5)

    def update(self, dt):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.15
        self.life -= dt
        return self.life > 0

    def draw(self, screen):
        t = self.life / self.maxLife
        size = max(1, int(self.size * t))
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), size)


class Popup:
    def __init__(self, x, y, text, color):
        self.x, self.y = x, y
        self.text, self.color = text, color
        self.life = 0.8

    def update(self, dt):
        self.y -= 40 * dt
        self.life -= dt
        return self.life > 0


class FallingObject:
    def __init__(self, speed):
        x = random.randint(0, SCREEN_WIDTH - OBJ_SIZE)
        self.rect = pygame.Rect(x, -OBJ_SIZE, OBJ_SIZE, OBJ_SIZE)
        self.y = float(self.rect.y)
        self.speed = speed
        roll = random.random()
        if roll < BOMB_CHANCE:
            self.kind = "bomb"
            self.color = bombColor
        elif roll < BOMB_CHANCE + GOLD_CHANCE:
            self.kind = "gold"
            self.color = goldColor
        else:
            self.kind = "normal"
            self.color = random.choice(objectColors)

    def update(self):
        self.y += self.speed
        self.rect.y = int(self.y)

    def draw(self, screen, glow, ticks):
        cx, cy, r = self.rect.centerx, self.rect.centery, OBJ_SIZE // 2
        if self.kind == "gold":
            screen.blit(glow, (cx - glow.get_width() // 2, cy - glow.get_height() // 2))
        pygame.draw.circle(screen, shade(self.color, 0.7), (cx, cy), r)
        pygame.draw.circle(screen, self.color, (cx - 1, cy - 1), r - 2)
        pygame.draw.circle(screen, lerp_color(self.color, (255, 255, 255), 0.6), (cx - r // 3, cy - r // 3), r // 3)
        if self.kind == "bomb":
            pygame.draw.circle(screen, (220, 40, 40), (cx, cy), r, 2)
            fx, fy = cx + 4, cy - r - 6
            pygame.draw.line(screen, (150, 110, 60), (cx, cy - r), (fx, fy), 3)
            if (ticks // 80) % 2 == 0:
                pygame.draw.circle(screen, (255, 230, 120), (fx, fy), 4)
                pygame.draw.circle(screen, (255, 140, 40), (fx, fy), 2)


class Game:
    def __init__(self):
        self.highScore = load_high_score()
        self.particles = []
        self.popups = []
        self.reset()

    def reset(self):
        self.bucket = pygame.Rect(SCREEN_WIDTH // 2 - BUCKET_W // 2,
                                  SCREEN_HEIGHT - BUCKET_H - 20, BUCKET_W, BUCKET_H)
        self.objects = []
        self.score = 0
        self.level = 1
        self.lives = START_LIVES
        self.gameOver = False
        self.newRecord = False
        self.flash = 0.0
        self.shake = 0.0
        self.levelBanner = 0.0
        self.startTime = pygame.time.get_ticks()
        self.lastSpawn = self.startTime + COUNTDOWN_MS

    def counting_down(self):
        return pygame.time.get_ticks() - self.startTime < COUNTDOWN_MS

    def fall_speed(self):
        return START_FALL_SPEED + (self.level - 1) * FALL_SPEED_STEP

    def bucket_speed(self):
        return START_BUCKET_SPEED + (self.level - 1) * BUCKET_SPEED_STEP

    def spawn_interval(self):
        return max(MIN_SPAWN_MS, START_SPAWN_MS - (self.level - 1) * 80)

    def burst(self, x, y, color, count=14, speed=4.0):
        for _ in range(count):
            self.particles.append(Particle(x, y, color, speed))

    def update(self, held):
        if self.gameOver:
            return

        speed = self.bucket_speed()
        dx = (held['d'] - held['a']) * speed
        dy = (held['s'] - held['w']) * speed
        self.bucket.x = max(0, min(SCREEN_WIDTH - BUCKET_W, round(self.bucket.x + dx)))
        self.bucket.y = max(SCREEN_HEIGHT // 2, min(SCREEN_HEIGHT - BUCKET_H, round(self.bucket.y + dy)))

        if self.counting_down():
            return

        now = pygame.time.get_ticks()
        if now - self.lastSpawn >= self.spawn_interval():
            self.objects.append(FallingObject(self.fall_speed()))
            self.lastSpawn = now

        for obj in self.objects[:]:
            obj.update()
            if obj.rect.colliderect(self.bucket):
                self.objects.remove(obj)
                cx, cy = obj.rect.centerx, self.bucket.top
                if obj.kind == "bomb":
                    self.burst(cx, cy, (255, 150, 40), 28, 6.0)
                    self.burst(cx, cy, (80, 80, 80), 12, 3.0)
                    self.lose_life()
                elif obj.kind == "gold":
                    self.score += GOLD_POINTS
                    self.burst(cx, cy, goldColor, 22, 5.0)
                    self.popups.append(Popup(cx, cy - 10, f"+{GOLD_POINTS}", goldColor))
                else:
                    self.score += 1
                    self.burst(cx, cy, obj.color)
                    self.popups.append(Popup(cx, cy - 10, "+1", (255, 255, 255)))
                newLevel = 1 + self.score // POINTS_PER_LEVEL
                if newLevel > self.level:
                    self.levelBanner = 1.5
                self.level = newLevel
            elif obj.rect.bottom >= SCREEN_HEIGHT:
                self.objects.remove(obj)
                if obj.kind != "bomb":
                    self.burst(obj.rect.centerx, SCREEN_HEIGHT - 6, obj.color, 10, 3.0)
                    self.lose_life()
            if self.gameOver:
                break

    def lose_life(self):
        self.lives -= 1
        self.flash = 0.35
        self.shake = 0.3
        if self.lives <= 0:
            self.gameOver = True
            if self.score > self.highScore:
                self.highScore = self.score
                self.newRecord = True
                save_high_score(self.score)

    def update_effects(self, dt):
        self.particles = [p for p in self.particles if p.update(dt)]
        self.popups = [p for p in self.popups if p.update(dt)]
        self.flash = max(0.0, self.flash - dt)
        self.shake = max(0.0, self.shake - dt)
        self.levelBanner = max(0.0, self.levelBanner - dt)

    def draw_bucket(self, surf):
        b = self.bucket
        top, bottom = b.top, b.bottom
        pygame.draw.ellipse(surf, (15, 25, 55), (b.left + 6, bottom - 3, b.width - 12, 8))
        for i in range(b.height):
            t = i / b.height
            inset = int(12 * t)
            pygame.draw.line(surf, lerp_color(bucketLight, bucketDark, t), (b.left + inset, top + i), (b.right - inset, top + i))
        pygame.draw.line(surf, lerp_color(bucketLight, (255, 255, 255), 0.3), (b.left + 10, top + 12), (b.right - 10, top + 12), 2)
        pygame.draw.rect(surf, rimColor, (b.left - 5, top - 5, b.width + 10, 8), border_radius=4)
        pygame.draw.line(surf, (255, 255, 255), (b.left + 4, top + 4), (b.left + 14, bottom - 4), 2)

    def draw_hud(self, screen, fonts, connected, address):
        panel = pygame.Surface((190, 118), pygame.SRCALPHA)
        pygame.draw.rect(panel, panelColor, panel.get_rect(), border_radius=14)
        screen.blit(panel, (12, 12))
        screen.blit(fonts["big"].render(str(self.score), True, textColor), (26, 16))
        screen.blit(fonts["small"].render("SCORE", True, mutedText), (28, 62))
        screen.blit(fonts["small"].render(f"LEVEL {self.level}", True, mutedText), (110, 24))
        screen.blit(fonts["small"].render(f"BEST {self.highScore}", True, mutedText), (110, 48))
        for i in range(START_LIVES):
            color = heartColor if i < self.lives else (70, 80, 110)
            draw_heart(screen, 28 + i * 28, 92, 20, color)

        text = f"Player: {address}" if connected else f"Waiting on {HOST_IP}:{PORT}"
        label = fonts["small"].render(text, True, textColor)
        w = label.get_width() + 42
        pill = pygame.Surface((w, 34), pygame.SRCALPHA)
        pygame.draw.rect(pill, panelColor, pill.get_rect(), border_radius=17)
        x = SCREEN_WIDTH - w - 12
        screen.blit(pill, (x, 12))
        dot = (80, 220, 120) if connected else (255, 190, 60)
        if connected or (pygame.time.get_ticks() // 500) % 2 == 0:
            pygame.draw.circle(screen, dot, (x + 18, 29), 6)
        screen.blit(label, (x + 32, 29 - label.get_height() // 2))

    def draw_centered(self, screen, font, text, color, y):
        surf = font.render(text, True, color)
        screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, y))
        return surf.get_height()

    def draw(self, screen, frame, background, glow, fonts, connected, address):
        ticks = pygame.time.get_ticks()
        frame.blit(background, (0, 0))
        for obj in self.objects:
            obj.draw(frame, glow, ticks)
        self.draw_bucket(frame)
        for p in self.particles:
            p.draw(frame)
        for p in self.popups:
            surf = fonts["mid"].render(p.text, True, p.color)
            surf.set_alpha(int(255 * min(1.0, p.life / 0.5)))
            frame.blit(surf, (p.x - surf.get_width() // 2, p.y))

        ox = oy = 0
        if self.shake > 0:
            ox, oy = random.randint(-6, 6), random.randint(-6, 6)
        screen.fill(skyTop)
        screen.blit(frame, (ox, oy))

        if self.flash > 0:
            red = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            red.fill((255, 40, 40, int(120 * self.flash / 0.35)))
            screen.blit(red, (0, 0))

        self.draw_hud(screen, fonts, connected, address)

        if self.levelBanner > 0 and not self.gameOver:
            surf = fonts["big"].render(f"Level {self.level}!", True, goldColor)
            surf.set_alpha(int(255 * min(1.0, self.levelBanner)))
            screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, 140))

        if not connected:
            self.draw_centered(screen, fonts["mid"], "Start the client to play", textColor, SCREEN_HEIGHT // 2 - 20)

        if connected and self.counting_down() and not self.gameOver:
            elapsed = ticks - self.startTime
            left = (COUNTDOWN_MS - elapsed) // 1000 + 1
            pulse = 1.0 + 0.4 * (1 - (elapsed % 1000) / 1000)
            num = fonts["huge"].render(str(left), True, textColor)
            num = pygame.transform.smoothscale(num, (int(num.get_width() * pulse), int(num.get_height() * pulse)))
            screen.blit(num, (SCREEN_WIDTH // 2 - num.get_width() // 2, SCREEN_HEIGHT // 2 - num.get_height() // 2 - 30))
            self.draw_centered(screen, fonts["small"], "GET READY", mutedText, SCREEN_HEIGHT // 2 + 50)

        if self.gameOver:
            dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            dim.fill((5, 10, 25, 150))
            screen.blit(dim, (0, 0))
            card = pygame.Rect(0, 0, 400, 205)
            card.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
            cs = pygame.Surface(card.size, pygame.SRCALPHA)
            pygame.draw.rect(cs, (20, 32, 70, 235), cs.get_rect(), border_radius=20)
            pygame.draw.rect(cs, (255, 255, 255, 40), cs.get_rect(), 2, border_radius=20)
            screen.blit(cs, card.topleft)
            y = card.top + 22
            y += self.draw_centered(screen, fonts["big"], "GAME OVER", heartColor, y) + 8
            y += self.draw_centered(screen, fonts["mid"], f"Score  {self.score}", textColor, y) + 6
            if self.newRecord:
                y += self.draw_centered(screen, fonts["mid"], "New high score!", goldColor, y) + 6
            else:
                y += self.draw_centered(screen, fonts["small"], f"Best  {self.highScore}", mutedText, y) + 12
            if (ticks // 600) % 2 == 0:
                self.draw_centered(screen, fonts["small"], "Press R on the client to play again", mutedText, card.bottom - 36)


def load_font(size, bold=False):
    for name in ("segoeui", "helvetica", "arial"):
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.SysFont(None, int(size * 1.3), bold=bold)


def GameLoop():
    global restartRequested, playing

    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption('Welcome to CCN games - Bucket Catch')
    fps = pygame.time.Clock()
    fonts = {
        "small": load_font(18, bold=True),
        "mid": load_font(26, bold=True),
        "big": load_font(40, bold=True),
        "huge": load_font(110, bold=True),
    }
    background = make_background()
    glow = make_glow(28, goldColor)
    frame = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

    game = Game()
    wasConnected = False

    while playing:
        dt = fps.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                playing = False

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
            game.reset()
        wasConnected = connected

        if connected:
            game.update(held)
        game.update_effects(dt)

        game.draw(screen, frame, background, glow, fonts, connected, address)
        pygame.display.update()

    pygame.quit()
    sys.exit()


if __name__ == '__main__':
    t2 = threading.Thread(target=ServerThread, daemon=True)
    t2.start()
    GameLoop()
