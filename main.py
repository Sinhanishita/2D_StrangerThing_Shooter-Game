"""main.py

Single-file Pygame shooter upgraded to a class-based structure.

Important: This file intentionally uses ONLY the asset filenames you specified.
Do NOT rename or add assets. The loader will look for the files in the
script directory first, then in an "assets/" subfolder if present.

Required image filenames (exact):
 - background.jpeg
 - player.png
 - enemy.png
 - bullet.png
 - ufo.png

Required sound filenames (exact):
 - background.mp3
 - laser.wav
 - explosion.wav

The code is organized into classes: Game, Player, Enemy, Bullet, PowerUp.
Power-up icons are drawn procedurally (no extra image files required).
"""

import os
import random
import pygame
from pygame import mixer


class AssetLoader:
    """Load assets from either current directory or an 'assets' subfolder.

    This loader only tries the filenames given by the user (no new filenames).
    If an image is missing, it returns a simple placeholder surface.
    """

    def __init__(self, base_dir=None):
        self.base_dir = base_dir or os.path.dirname(__file__)
        # also check assets/ inside base_dir
        self.assets_dir = os.path.join(self.base_dir, 'assets')

    def _try_paths(self, filename):
        # return first existing path or the first path (for informative errors)
        p1 = os.path.join(self.base_dir, filename)
        p2 = os.path.join(self.assets_dir, filename)
        if os.path.exists(p1):
            return p1
        if os.path.exists(p2):
            return p2
        return p1

    def load_image(self, filename, size=None):
        path = self._try_paths(filename)
        try:
            img = pygame.image.load(path).convert_alpha()
            if size:
                img = pygame.transform.scale(img, size)
            return img
        except Exception:
            # placeholder: colored rect with the filename text
            w, h = size if size else (48, 36)
            surf = pygame.Surface((w, h), pygame.SRCALPHA)
            surf.fill((50, 50, 50))
            try:
                f = pygame.font.SysFont(None, 16)
                txt = f.render(os.path.basename(filename), True, (255, 255, 255))
                surf.blit(txt, (4, h // 2 - 8))
            except Exception:
                pass
            return surf

    def load_sound(self, filename):
        path = self._try_paths(filename)
        try:
            return mixer.Sound(path)
        except Exception:
            return None


class Bullet(pygame.sprite.Sprite):
    def __init__(self, x, y, vy=-10, image=None):
        super().__init__()
        self.image = image if image else pygame.Surface((6, 12))
        self.rect = self.image.get_rect(center=(x, y))
        self.vy = vy

    def update(self, dt):
        self.rect.y += int(self.vy * (dt / 16))  # scale movement by dt
        if self.rect.bottom < 0 or self.rect.top > Game.SCREEN_HEIGHT:
            self.kill()


class Enemy(pygame.sprite.Sprite):
    """Enemy with three types: A (normal), B (faster/downward), C (tank, 2 hp).

    Uses only the provided enemy image(s). Type C will use ufo.png if present.
    """

    TYPES = {
        'A': {'score': 10, 'speed': 1.6, 'drop_chance': 0.18, 'hp': 1},
        'B': {'score': 20, 'speed': 2.5, 'drop_chance': 0.20, 'hp': 1},
        'C': {'score': 40, 'speed': 0.9, 'drop_chance': 0.30, 'hp': 2},
    }

    def __init__(self, x, y, etype, images, level_multiplier=1.0):
        super().__init__()
        self.etype = etype
        # select image: A/B use enemy.png, C uses ufo.png (if available)
        self.image = images.get('C') if etype == 'C' and images.get('C') else images.get('A')
        self.rect = self.image.get_rect(topleft=(x, y))
        cfg = self.TYPES[etype]
        self.hp = cfg['hp']
        base_speed = cfg['speed'] * level_multiplier
        # horizontal speed with random direction
        self.vx = base_speed if random.choice([True, False]) else -base_speed
        self.drop_chance = cfg['drop_chance']

        self._last_move_down = pygame.time.get_ticks()

    def update(self, dt):
        # horizontal movement
        self.rect.x += int(self.vx * (dt / 16))
        if self.rect.left <= 0:
            self.rect.left = 0
            self.vx = abs(self.vx)
            self._maybe_move_down()
        elif self.rect.right >= Game.SCREEN_WIDTH:
            self.rect.right = Game.SCREEN_WIDTH
            self.vx = -abs(self.vx)
            self._maybe_move_down()

        # Type B: occasional downward drift
        if self.etype == 'B' and random.random() < 0.001 * max(1, Game.current_level):
            self.rect.y += 6

    def _maybe_move_down(self):
        now = pygame.time.get_ticks()
        if now - self._last_move_down > 400:
            self.rect.y += 12
            self._last_move_down = now


class PowerUp(pygame.sprite.Sprite):
    """Power-ups drop as simple colored icons (no extra image files required).

    Types: 'rapid' (faster fire), 'double' (double shot), 'shield' (one collision protected)
    """

    COLORS = {'rapid': (255, 120, 0), 'double': (120, 255, 0), 'shield': (0, 160, 255)}

    def __init__(self, x, y, ptype):
        super().__init__()
        self.ptype = ptype
        s = 22
        surf = pygame.Surface((s, s), pygame.SRCALPHA)
        surf.fill(self.COLORS.get(ptype, (200, 200, 200)))
        # optionally draw a letter
        try:
            f = pygame.font.SysFont(None, 18)
            txt = {'rapid': 'R', 'double': 'D', 'shield': 'S'}.get(ptype, '?')
            r = f.render(txt, True, (0, 0, 0))
            surf.blit(r, (s // 4, s // 4))
        except Exception:
            pass
        self.image = surf
        self.rect = self.image.get_rect(center=(x, y))
        self.vy = 2

    def update(self, dt):
        self.rect.y += int(self.vy * (dt / 16))
        if self.rect.top > Game.SCREEN_HEIGHT:
            self.kill()


class Player(pygame.sprite.Sprite):
    def __init__(self, x, y, image, bullet_image):
        super().__init__()
        self.image = image
        self.rect = self.image.get_rect(midbottom=(x, y))
        self.speed = 6

        # shooting
        self.base_fire_delay = 380
        self.fire_delay = self.base_fire_delay
        self.last_shot = 0
        self.double_shot = False
        self.rapid_end = 0
        self.double_end = 0
        self.shield = False

        self.bullet_image = bullet_image

    def update(self, dt, keys):
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.rect.x -= int(self.speed * (dt / 16))
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.rect.x += int(self.speed * (dt / 16))
        # clamp
        self.rect.left = max(0, self.rect.left)
        self.rect.right = min(Game.SCREEN_WIDTH, self.rect.right)

        now = pygame.time.get_ticks()
        if now > self.rapid_end:
            self.fire_delay = self.base_fire_delay
        if now > self.double_end:
            self.double_shot = False

    def can_shoot(self):
        return pygame.time.get_ticks() - self.last_shot >= self.fire_delay

    def shoot(self, bullets_group, laser_sound=None):
        if not self.can_shoot():
            return
        self.last_shot = pygame.time.get_ticks()
        cx = self.rect.centerx
        top = self.rect.top
        if self.double_shot:
            bullets_group.add(Bullet(cx - 10, top, image=self.bullet_image))
            bullets_group.add(Bullet(cx + 10, top, image=self.bullet_image))
        else:
            bullets_group.add(Bullet(cx, top, image=self.bullet_image))
        if laser_sound:
            try:
                laser_sound.play()
            except Exception:
                pass

    def apply_powerup(self, ptype, duration_ms=5000):
        now = pygame.time.get_ticks()
        if ptype == 'rapid':
            self.fire_delay = max(80, int(self.base_fire_delay / 3))
            self.rapid_end = now + duration_ms
        elif ptype == 'double':
            self.double_shot = True
            self.double_end = now + duration_ms
        elif ptype == 'shield':
            self.shield = True


class Game:
    SCREEN_WIDTH = 800
    SCREEN_HEIGHT = 600
    current_level = 1

    def __init__(self):
        pygame.init()
        mixer.init()
        pygame.display.set_caption('Stranger Thing - Shooter')
        self.screen = pygame.display.set_mode((self.SCREEN_WIDTH, self.SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.running = True

        # asset loader (only uses filenames the user specified)
        self.loader = AssetLoader()

        # load only the filenames requested by the user
        self.bg = self.loader.load_image('background.jpeg', (self.SCREEN_WIDTH, self.SCREEN_HEIGHT))
        self.player_img = self.loader.load_image('player.png', (48, 36))
        self.enemy_img = self.loader.load_image('enemy.png', (40, 32))
        self.ufo_img = self.loader.load_image('ufo.png', (48, 36))
        self.bullet_img = self.loader.load_image('bullet.png', (6, 12))

        # sounds
        self.laser_sound = self.loader.load_sound('laser.wav')
        self.explosion_sound = self.loader.load_sound('explosion.wav')
        # background music play (looping)
        try:
            music_path = self.loader._try_paths('background.mp3')
            if os.path.exists(music_path):
                mixer.music.load(music_path)
                mixer.music.play(-1)
        except Exception:
            pass

        # fonts
        self.font = pygame.font.SysFont(None, 24)
        self.large = pygame.font.SysFont(None, 64)

        # groups
        self.player_group = pygame.sprite.GroupSingle()
        self.enemy_group = pygame.sprite.Group()
        self.bullets = pygame.sprite.Group()
        self.powerups = pygame.sprite.Group()

        # game variables
        self.state = 'menu'  # menu, level_start, playing, game_over
        self.score = 0
        self.level = 1
        Game.current_level = 1

        # level spawn controls
        self.base_enemies = 6
        self.enemies_to_spawn = 0
        self.spawned_enemies = 0
        self.last_spawn = 0
        self.spawn_delay = 1200

        self.show_level_until = 0

        # initialize player
        self.player = Player(self.SCREEN_WIDTH // 2, self.SCREEN_HEIGHT - 8, self.player_img, self.bullet_img)
        self.player_group.add(self.player)

    # ----------------- level & spawn logic -----------------
    def start_level(self, level):
        self.level = level
        Game.current_level = level
        self.enemies_to_spawn = self.base_enemies + (level - 1) * 2
        self.spawned_enemies = 0
        self.last_spawn = 0
        # spawn faster with level
        self.spawn_delay = max(280, 1200 - (level - 1) * 120)
        # show LEVEL text for 1.5s
        self.show_level_until = pygame.time.get_ticks() + 1500
        self.state = 'level_start'

    def spawn_enemy(self):
        # probabilities shift with level: more Bs and Cs at higher levels
        r = random.random()
        pA = max(0.65 - (self.level - 1) * 0.04, 0.35)
        pB = min(0.25 + (self.level - 1) * 0.03, 0.45)
        if r < pA:
            et = 'A'
        elif r < pA + pB:
            et = 'B'
        else:
            et = 'C'

        x = random.randint(8, self.SCREEN_WIDTH - 48)
        y = random.randint(8, 120)
        images = {'A': self.enemy_img, 'B': self.enemy_img, 'C': self.ufo_img}
        # level multiplier increases movement speed for enemies
        multiplier = 1.0 + (self.level - 1) * 0.12
        e = Enemy(x, y, et, images, level_multiplier=multiplier)
        self.enemy_group.add(e)
        self.spawned_enemies += 1

    def maybe_drop_powerup(self, x, y):
        # drop chance depends slightly on level
        if random.random() < 0.20 + (self.level - 1) * 0.02:
            p = random.choice(['rapid', 'double', 'shield'])
            self.powerups.add(PowerUp(x, y, p))

    # ----------------- events / update / draw -----------------
    def handle_events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
            elif ev.type == pygame.KEYDOWN:
                if self.state == 'menu':
                    if ev.key == pygame.K_RETURN:
                        # reset
                        self.score = 0
                        self.enemy_group.empty()
                        self.bullets.empty()
                        self.powerups.empty()
                        self.player = Player(self.SCREEN_WIDTH // 2, self.SCREEN_HEIGHT - 8, self.player_img, self.bullet_img)
                        self.player_group.add(self.player)
                        self.start_level(1)
                    elif ev.key == pygame.K_ESCAPE:
                        self.running = False
                elif self.state == 'playing':
                    if ev.key == pygame.K_SPACE:
                        self.player.shoot(self.bullets, laser_sound=self.laser_sound)
                elif self.state == 'game_over':
                    if ev.key == pygame.K_RETURN:
                        self.state = 'menu'

    def update(self, dt):
        keys = pygame.key.get_pressed()
        if self.state == 'level_start':
            if pygame.time.get_ticks() > self.show_level_until:
                self.state = 'playing'

        elif self.state == 'playing':
            now = pygame.time.get_ticks()
            # spawn enemies over time
            if self.spawned_enemies < self.enemies_to_spawn and now - self.last_spawn > self.spawn_delay:
                self.spawn_enemy()
                self.last_spawn = now

            # update groups
            self.player_group.update(dt, keys)
            self.enemy_group.update(dt)
            self.bullets.update(dt)
            self.powerups.update(dt)

            # bullets -> enemies
            hits = pygame.sprite.groupcollide(self.enemy_group, self.bullets, False, True)
            for enemy, bullets in hits.items():
                enemy.hp -= len(bullets)
                if enemy.hp <= 0:
                    # add score
                    s = Enemy.TYPES[enemy.etype]['score']
                    self.score += s
                    # explosion sound
                    try:
                        if self.explosion_sound:
                            self.explosion_sound.play()
                    except Exception:
                        pass
                    # maybe drop powerup
                    if random.random() < enemy.drop_chance:
                        self.maybe_drop_powerup(enemy.rect.centerx, enemy.rect.centery)
                    enemy.kill()

            # player collects powerups
            collected = pygame.sprite.spritecollide(self.player, self.powerups, True)
            for pu in collected:
                self.player.apply_powerup(pu.ptype)

            # collision: enemy hits player
            enemy_hits = pygame.sprite.spritecollide(self.player, self.enemy_group, False)
            if enemy_hits:
                if self.player.shield:
                    self.player.shield = False
                    # destroy one enemy
                    enemy_hits[0].kill()
                else:
                    self.state = 'game_over'

            # level complete?
            if self.spawned_enemies >= self.enemies_to_spawn and len(self.enemy_group) == 0:
                pygame.time.delay(150)
                self.start_level(self.level + 1)

        else:
            # menu/game_over still animate player (optional)
            self.player_group.update(dt, keys)

    def draw_text_center(self, text, y, size=36, color=(255, 255, 255)):
        f = pygame.font.SysFont(None, size)
        surf = f.render(text, True, color)
        r = surf.get_rect(center=(self.SCREEN_WIDTH // 2, y))
        self.screen.blit(surf, r)

    def draw(self):
        # background
        self.screen.blit(self.bg, (0, 0))

        if self.state in ('playing', 'level_start'):
            self.enemy_group.draw(self.screen)
            self.bullets.draw(self.screen)
            self.powerups.draw(self.screen)
            self.player_group.draw(self.screen)

            # HUD
            sc = self.font.render(f'Score: {self.score}', True, (255, 255, 255))
            lv = self.font.render(f'Level: {self.level}', True, (255, 255, 255))
            self.screen.blit(sc, (10, 8))
            self.screen.blit(lv, (10, 32))
            if self.player.shield:
                sh = self.font.render('SHIELD', True, (0, 200, 255))
                self.screen.blit(sh, (self.SCREEN_WIDTH - 100, 8))

            if self.state == 'level_start' and pygame.time.get_ticks() < self.show_level_until:
                self.draw_text_center(f'LEVEL {self.level}', self.SCREEN_HEIGHT // 2, size=72)

        elif self.state == 'menu':
            # title/menu
            self.draw_text_center('STRANGER THING - SHOOTER', 140, size=48)
            self.draw_text_center('PRESS ENTER TO START', 280, size=28)
            self.draw_text_center('ESC TO QUIT', 320, size=20)

        elif self.state == 'game_over':
            self.draw_text_center('GAME OVER', 200, size=64)
            self.draw_text_center(f'FINAL SCORE: {self.score}', 280, size=28)
            self.draw_text_center('PRESS ENTER TO RETURN TO MENU', 340, size=20)

        pygame.display.flip()

    def run(self):
        while self.running:
            dt = self.clock.tick(60)
            self.handle_events()
            self.update(dt)
            self.draw()


def main():
    game = Game()
    game.run()


if __name__ == '__main__':
    main()
