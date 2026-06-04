import array
import math
import random
import sys
from pathlib import Path

import pygame

pygame.mixer.pre_init(44100, -16, 1, 512)
pygame.init()

WIDTH, HEIGHT = 400, 600
FPS = 60

SKY = (135, 206, 235)
WHITE = (255, 255, 255)
PIPE = (70, 170, 75)
PIPE_DARK = (45, 120, 50)
BLACK = (0, 0, 0)
RED = (220, 40, 40)
GOLD = (245, 190, 40)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Flappy Bird")
clock = pygame.time.Clock()

font = pygame.font.Font(None, 38)
small_font = pygame.font.Font(None, 26)
title_font = pygame.font.Font(None, 56)

GRAVITY = 900
FLAP_STRENGTH = -330
PIPE_SPEED = 210
PIPE_WIDTH = 80
PIPE_GAP = 155
PIPE_INTERVAL = 1.35
MAX_DIFFICULTY = 7
CLOUD_INTERVAL = 2.4
BIRD_SIZE = 44
BIRD_ANIMATION_SPEED = 0.12
HITBOX_WIDTH = 24
HITBOX_HEIGHT = 20
MUSIC_FILE = "retro_chiptune_loop.mp3"
MUSIC_VOLUME = 0.34


def make_tone(frequency, duration, volume=0.35, end_frequency=None, noise=0.0):
    sample_rate = 44100
    sample_count = int(sample_rate * duration)
    samples = array.array("h")
    end_frequency = end_frequency or frequency
    phase = 0

    for i in range(sample_count):
        progress = i / sample_count
        frequency_now = frequency + (end_frequency - frequency) * progress
        phase += 2 * math.pi * frequency_now / sample_rate
        fade_in = min(1, i / (sample_rate * 0.01))
        fade_out = min(1, (sample_count - i) / (sample_rate * 0.03))
        fade = min(fade_in, fade_out)
        wave = math.sin(phase)

        if noise:
            wave = wave * (1 - noise) + random.uniform(-1, 1) * noise

        samples.append(int(32767 * volume * fade * wave))

    return pygame.mixer.Sound(buffer=samples)


def make_sound_sequence(parts):
    if not pygame.mixer.get_init():
        return None

    sample_rate = 44100
    samples = array.array("h")

    for part in parts:
        frequency, end_frequency, duration, volume, noise = part
        sample_count = int(sample_rate * duration)
        phase = 0

        for i in range(sample_count):
            progress = i / sample_count
            frequency_now = frequency + (end_frequency - frequency) * progress
            phase += 2 * math.pi * frequency_now / sample_rate
            fade_in = min(1, i / (sample_rate * 0.004))
            fade_out = min(1, (sample_count - i) / (sample_rate * 0.025))
            fade = min(fade_in, fade_out)
            wave = math.sin(phase)

            if noise:
                wave = wave * (1 - noise) + random.uniform(-1, 1) * noise

            samples.append(int(32767 * volume * fade * wave))

    return pygame.mixer.Sound(buffer=samples)


def load_sounds():
    if not pygame.mixer.get_init():
        return {"flap": None, "score": None, "crash": None}

    return {
        "flap": make_sound_sequence([
            (1250, 520, 0.07, 0.24, 0.04),
            (620, 260, 0.05, 0.14, 0.10),
        ]),
        "score": make_sound_sequence([
            (330, 330, 0.08, 0.18, 0.0),
            (0, 0, 0.025, 0.0, 0.0),
            (494, 494, 0.08, 0.19, 0.0),
            (0, 0, 0.025, 0.0, 0.0),
            (659, 659, 0.10, 0.20, 0.0),
            (0, 0, 0.025, 0.0, 0.0),
            (988, 880, 0.18, 0.17, 0.0),
        ]),
        "crash": make_sound_sequence([
            (180, 60, 0.16, 0.36, 0.30),
            (95, 48, 0.18, 0.30, 0.50),
            (52, 32, 0.14, 0.23, 0.65),
        ]),
    }


def play_sound(sound):
    if sound:
        sound.play()


def start_background_music():
    music_path = Path(__file__).with_name(MUSIC_FILE)

    if not pygame.mixer.get_init() or not music_path.exists():
        return

    if pygame.mixer.music.get_busy():
        return

    try:
        pygame.mixer.music.load(music_path)
        pygame.mixer.music.set_volume(MUSIC_VOLUME)
        pygame.mixer.music.play(-1)
    except pygame.error:
        pass


def stop_background_music():
    if pygame.mixer.get_init():
        pygame.mixer.music.fadeout(500)


def toggle_background_music(game_data):
    game_data["music_enabled"] = not game_data["music_enabled"]

    if game_data["music_enabled"] and game_data["state"] != "start":
        start_background_music()
    else:
        stop_background_music()


def load_bird_frames():
    sheet_path = Path(__file__).with_name("bird_2_blue.png")
    sheet = pygame.image.load(sheet_path).convert_alpha()

    frames = []
    frame_size = 32
    row = 0

    for col in range(3):
        frame_rect = pygame.Rect(col * frame_size, row * frame_size, frame_size, frame_size)
        frame = sheet.subsurface(frame_rect)
        frame = pygame.transform.scale(frame, (BIRD_SIZE, BIRD_SIZE))
        frame = pygame.transform.flip(frame, True, False)
        frames.append(frame)

    return frames


BIRD_FRAMES = load_bird_frames()
SOUNDS = load_sounds()


class Bird:
    def __init__(self):
        self.rect = pygame.Rect(0, 0, HITBOX_WIDTH, HITBOX_HEIGHT)
        self.rect.center = (100, HEIGHT // 2)
        self.velocity = 0
        self.rotation = 0
        self.animation_index = 0
        self.animation_timer = 0

    def flap(self):
        self.velocity = FLAP_STRENGTH
        self.rotation = -30

    def update(self, dt):
        self.velocity += GRAVITY * dt
        self.rect.centery += round(self.velocity * dt)

        if self.velocity < 0:
            self.rotation = max(self.rotation - 500 * dt, -30)
        else:
            self.rotation = min(self.rotation + 220 * dt, 90)

        self.animation_timer += dt
        if self.animation_timer >= BIRD_ANIMATION_SPEED:
            self.animation_index = (self.animation_index + 1) % len(BIRD_FRAMES)
            self.animation_timer = 0

    def draw(self, surface):
        frame = BIRD_FRAMES[self.animation_index]
        rotated_frame = pygame.transform.rotate(frame, -self.rotation)
        rotated_rect = rotated_frame.get_rect(center=self.rect.center)
        surface.blit(rotated_frame, rotated_rect)


class PipePair:
    def __init__(self, x, gap):
        max_top_height = HEIGHT - gap - 120
        top_height = random.randint(70, max_top_height)
        bottom_y = top_height + gap

        self.top = pygame.Rect(x, 0, PIPE_WIDTH, top_height)
        self.bottom = pygame.Rect(x, bottom_y, PIPE_WIDTH, HEIGHT - bottom_y)
        self.scored = False

    def update(self, dt, speed):
        move = round(speed * dt)
        self.top.x -= move
        self.bottom.x -= move

    def draw(self, surface):
        pygame.draw.rect(surface, PIPE, self.top, border_radius=8)
        pygame.draw.rect(surface, PIPE, self.bottom, border_radius=8)

        top_lip = pygame.Rect(self.top.x - 6, self.top.bottom - 18, PIPE_WIDTH + 12, 18)
        bottom_lip = pygame.Rect(self.bottom.x - 6, self.bottom.y, PIPE_WIDTH + 12, 18)

        pygame.draw.rect(surface, PIPE_DARK, top_lip, border_radius=6)
        pygame.draw.rect(surface, PIPE_DARK, bottom_lip, border_radius=6)

    def collides_with(self, rect):
        return rect.colliderect(self.top) or rect.colliderect(self.bottom)

    def off_screen(self):
        return self.top.right < 0


class Cloud:
    def __init__(self):
        self.x = WIDTH + 50
        self.y = random.randint(35, 130)
        self.speed = random.randint(35, 70)

    def update(self, dt):
        self.x -= self.speed * dt

    def draw(self, surface):
        x = round(self.x)
        y = self.y
        pygame.draw.circle(surface, WHITE, (x, y), 18)
        pygame.draw.circle(surface, WHITE, (x + 20, y), 22)
        pygame.draw.circle(surface, WHITE, (x + 42, y), 18)
        pygame.draw.circle(surface, WHITE, (x + 12, y - 14), 16)
        pygame.draw.circle(surface, WHITE, (x + 31, y - 15), 17)

    def off_screen(self):
        return self.x < -80


def reset_game():
    return {
        "bird": Bird(),
        "pipes": [],
        "clouds": [],
        "pipe_timer": 0,
        "cloud_timer": 0,
        "score": 0,
        "elapsed_time": 0,
        "difficulty": 0,
        "pipe_collisions_enabled": True,
        "music_enabled": True,
        "state": "start",
    }


def draw_text_center(surface, text, font_obj, color, y):
    image = font_obj.render(text, True, color)
    rect = image.get_rect(center=(WIDTH // 2, y))
    surface.blit(image, rect)


def draw_hud(surface, score, elapsed_time):
    score_text = font.render(f"Score: {score}", True, BLACK)
    timer_text = font.render(f"Time: {elapsed_time}s", True, BLACK)
    surface.blit(score_text, (12, 12))
    surface.blit(timer_text, (WIDTH - timer_text.get_width() - 12, 12))


def draw_debug_status(surface, pipe_collisions_enabled):
    if pipe_collisions_enabled:
        return

    debug_text = small_font.render("PIPE COLLISION OFF (A)", True, RED)
    surface.blit(debug_text, (12, HEIGHT - 30))


def draw_music_status(surface, music_enabled):
    label = "Music: ON (M)" if music_enabled else "Music: OFF (M)"
    music_text = small_font.render(label, True, BLACK)
    surface.blit(music_text, (WIDTH - music_text.get_width() - 12, HEIGHT - 30))


def get_difficulty(score, elapsed_time):
    score_level = score // 3
    time_level = elapsed_time // 10
    return min(MAX_DIFFICULTY, max(score_level, time_level))


def get_pipe_speed(difficulty):
    return PIPE_SPEED + difficulty * 18


def get_pipe_gap(difficulty):
    return max(118, PIPE_GAP - difficulty * 5)


def get_pipe_interval(difficulty):
    return max(1.0, PIPE_INTERVAL - difficulty * 0.04)


def draw_world(surface, game_data):
    surface.fill(SKY)

    for cloud in game_data["clouds"]:
        cloud.draw(surface)

    for pipe in game_data["pipes"]:
        pipe.draw(surface)

    game_data["bird"].draw(surface)


def start_playing(game_data):
    game_data["state"] = "playing"
    game_data["start_ticks"] = pygame.time.get_ticks()
    if game_data["music_enabled"]:
        start_background_music()
    game_data["bird"].flap()
    play_sound(SOUNDS["flap"])


def end_game(game_data):
    if game_data["state"] == "playing":
        game_data["elapsed_time"] = (pygame.time.get_ticks() - game_data["start_ticks"]) // 1000
        game_data["state"] = "game_over"
        play_sound(SOUNDS["crash"])


def reset_after_game_over(game_data):
    pipe_collisions_enabled = game_data["pipe_collisions_enabled"]
    music_enabled = game_data["music_enabled"]
    new_game = reset_game()
    new_game["pipe_collisions_enabled"] = pipe_collisions_enabled
    new_game["music_enabled"] = music_enabled
    return new_game


game = reset_game()

while True:
    dt = clock.tick(FPS) / 1000

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE and game["state"] == "start":
                start_playing(game)

            elif event.key == pygame.K_SPACE and game["state"] == "playing":
                game["bird"].flap()
                play_sound(SOUNDS["flap"])

            elif event.key == pygame.K_r and game["state"] == "game_over":
                game = reset_after_game_over(game)

            elif event.key == pygame.K_a:
                game["pipe_collisions_enabled"] = not game["pipe_collisions_enabled"]

            elif event.key == pygame.K_m:
                toggle_background_music(game)

    if game["state"] == "playing":
        game["elapsed_time"] = (pygame.time.get_ticks() - game["start_ticks"]) // 1000
        game["difficulty"] = get_difficulty(game["score"], game["elapsed_time"])
        pipe_speed = get_pipe_speed(game["difficulty"])
        pipe_gap = get_pipe_gap(game["difficulty"])
        pipe_interval = get_pipe_interval(game["difficulty"])

        game["bird"].update(dt)

        game["pipe_timer"] += dt
        if game["pipe_timer"] >= pipe_interval:
            game["pipes"].append(PipePair(WIDTH, pipe_gap))
            game["pipe_timer"] = 0

        game["cloud_timer"] += dt
        if game["cloud_timer"] >= CLOUD_INTERVAL:
            game["clouds"].append(Cloud())
            game["cloud_timer"] = 0

        for pipe in game["pipes"]:
            pipe.update(dt, pipe_speed)

            if not pipe.scored and pipe.top.right < game["bird"].rect.left:
                pipe.scored = True
                game["score"] += 1
                play_sound(SOUNDS["score"])

            if game["pipe_collisions_enabled"] and pipe.collides_with(game["bird"].rect):
                end_game(game)

        for cloud in game["clouds"]:
            cloud.update(dt)

        game["pipes"] = [pipe for pipe in game["pipes"] if not pipe.off_screen()]
        game["clouds"] = [cloud for cloud in game["clouds"] if not cloud.off_screen()]

        if game["bird"].rect.top <= 0 or game["bird"].rect.bottom >= HEIGHT:
            end_game(game)

    draw_world(screen, game)
    draw_hud(screen, game["score"], game["elapsed_time"])
    draw_debug_status(screen, game["pipe_collisions_enabled"])
    draw_music_status(screen, game["music_enabled"])

    if game["state"] == "start":
        draw_text_center(screen, "Sky Sprint", title_font, BLACK, 210)
        draw_text_center(screen, "Press SPACE to flap", small_font, BLACK, 270)
        draw_text_center(screen, "Dodge pipes. Score by passing them.", small_font, BLACK, 300)
        draw_text_center(screen, "A toggles pipe collisions. M toggles music.", small_font, BLACK, 330)

    elif game["state"] == "game_over":
        draw_text_center(screen, "Game Over", font, RED, 240)
        draw_text_center(screen, f"Score: {game['score']}   Time: {game['elapsed_time']}s", small_font, BLACK, 280)
        draw_text_center(screen, "Press R to Restart", small_font, BLACK, 315)

    pygame.display.update()
