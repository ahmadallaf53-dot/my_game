import pygame
import faulthandler
import math
import random
import sys
from pygame.locals import*
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
pygame.init()
# in case there isnt a audio output device
if not pygame.mixer.get_init():
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.mixer.quit()
    pygame.mixer.init()

(width, height) = (900, 900)

screen = pygame.display.set_mode((width, height), SCALED | FULLSCREEN)
_chache = {}
def load(path):
    if path not in _chache:
        _chache[path] = pygame.image.load(path).convert_alpha()
    return _chache[path]
pygame.display.set_caption('Hypergamie Dash')

clock = pygame.time.Clock()
FPS = 60
master_volume = 0.5
MUSIC_BASE=0.25
_sounds = []

def load_sound(path, base=1.0):
    s = pygame.mixer.Sound(path)
    _sounds.append((s, base))
    s.set_volume(min(1.0, base*master_volume))
    return s

music_on = True
sounds_on = True

def apply_volumes():
    for s, base in _sounds:
        s.set_volume(min(1.0, base*master_volume) if sounds_on else 0)
    pygame.mixer.music.set_volume(MUSIC_BASE*master_volume if music_on else 0)

def set_master_volume(v):
    global master_volume
    master_volume = max(0.0, min(1.0, v))
    apply_volumes()

MUSIC_NORMAL = "The_Cave.ogg"
MUSIC_BOSS = "intense_music.ogg"
current_music= None

def play_music(path):
    global current_music
    if current_music == path:
        return
    current_music = path
    pygame.mixer.music.load(path)
    pygame.mixer.music.play(-1, fade_ms=500)
    apply_volumes()

class Character:
    def __init__(self, image_path, x, y, speed=5, size = 64, hitbox =None):

        sheet = load(image_path)# load character sheet
        
        #I really had difficulties with this part :

        
        s = sheet.get_width() // 4 # the sheet is 4 frames wide, so s is the width and height of ONE FRAME in pixels

        self.frames = []   # will become a list of lists: self.frames[direction][frame_number]
        for c in range(4):  # c = column = one walking direction
            column = []  # collects the 4 animation frames of this direction
            for r in range(4): # r = row = one animation frame of this direction
                figur = sheet.subsurface(c*s, r*s, s, s) # cut one frame out of the sheet: x, y, width, height
                figur = pygame.transform.scale(figur, (size,size)) 
                column.append(figur)  #add the frame to this direction's list
            self.frames.append(column)  # add the finished direction to the main list

        self.direction = 0
        self.frame_index = 0
        self.image = self.frames[0][0]
        self.rect = self.image.get_rect(topleft=(x, y))
        if hitbox:
            self.rect.inflate_ip(hitbox - size, hitbox-size)
        self.fpos = pygame.math.Vector2(self.rect.topleft)
        self.pos = pygame.math.Vector2(self.rect.center)
        self.speed = speed 

    def draw(self, surface, lift=0):
        surface.blit(self.image, self.image.get_rect(center=(self.rect.centerx, self.rect.centery - lift)))

    def move(self, dx, dy, boundary):
        new_x = self.fpos.x + dx
        new_y = self.fpos.y + dy

        self.fpos.x = max(boundary.left, min(new_x, boundary.right -self.rect.width))
        self.fpos.y = max(boundary.top, min(new_y, boundary.bottom - self.rect.height))
        self.rect.topleft = (round(self.fpos.x), round(self.fpos.y))
        

    def animate(self, dx, dy, step = 0.15):
        if abs(dy) > abs(dx) * 1.3:
            self.direction = 0 if dy > 0 else 1
        elif abs(dx) > abs(dy) * 1.3:
            self.direction = 3 if dx > 0 else 2 

        if dx or dy:
            self.frame_index += step

        else:
            self.frame_index = 0
  
  
        n = len(self.frames[self.direction])
        self.image = self.frames[self.direction][math.floor(self.frame_index) % n]



class Skeleton(Character): #this took a crashout and a million attempts/tutorials and its still not perfect
    def __init__(self, *args, hp = 4, **kwargs):
        super().__init__(*args, **kwargs)
        self.next_throw = 0 
        self.attack_range = 200 + 6
        self.hurt_until = 0
        self.hp = hp
        self.still = 0
        self.retreating = False#
        self.chasing = False

    def draw(self, surface):
        img = self.image
        if pygame.time.get_ticks() < self.hurt_until:
            img = img.copy()
            img.fill((200,0,0,0), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(img, img.get_rect(center=self.rect.center))

    def move_dir(self, v, speed): 
        if v.length() > 0:
            self.pos += v.normalize() * speed

            self.rect.center = (round(self.pos.x), round(self.pos.y))

    def free(self, v):
        r = self.rect.copy()
        r.center = pygame.math.Vector2(self.rect.center) + v.normalize()*(self.speed)
        if not screen_border.contains(r):
            return False

        for e in enemies:
            if e is not self:
                d_new = math.dist(r.center, e.rect.center)
                if d_new < ENEMY_GAP and d_new < math.dist(self.rect.center, e.rect.center):
                    return False
                
        return True
    def steer(self, v):
        side = getattr(self, "side", 1)
        for angle in (0, 40*side, -40*side, 80*side, -80*side):
            d = v.rotate(angle)
            if self.free(d):
                return d
        return None

        
              
    def chase(self, target, now):
        
        to_p = pygame.math.Vector2(target.rect.center) - self.rect.center
        dist = to_p.length()

        limit = self.attack_range -60 + (30 if self.retreating else 0)
        retreat = 0 < dist < limit and self.free(-to_p)
        self.retreating = retreat
        was_chasing = self.chasing
        self.chasing = dist> self.attack_range + (10 if was_chasing else 40 )
        self.animate(*to_p, step = -0.15 if retreat else 0.15)

        moved = False
        if self.chasing:
            d = self.steer(to_p)
            if d is not None:
                self.move_dir(d, self.speed)
                moved = True

        
        elif retreat:
            self.move_dir(-to_p, self.speed)
            moved = True
        if not moved:
            self.frame_index = 0
            s = int(self.rect.width + 3* math.sin(now/560))
            self.image = pygame.transform.scale(self.frames[self.direction][0], (s,s))

class Ninja(Skeleton):
    
    reach = 60
    min_dist = 55
    def __init__(self, image_path, x,y, speed=4, attack_path = "Attack.png"):
        super().__init__(image_path, x,y,speed, hp=6)
        sheet = load(attack_path)
        w = sheet.get_width() // 4
        self.attack_frames = [pygame.transform.scale(sheet.subsurface (i*w, 0, w, sheet.get_height()), (64,64)) for i in range(4) ]           
        self.attack_start = -1000
        self.next_attack = 0
        self.hit_done = True
        self.hit_ready = False
        

    def chase(self, target, now):
        to_p = pygame.math.Vector2(target.rect.center) -self.rect.center
        dist = to_p.length()
        t = now - self.attack_start


        if t < 400:
            self.image = self.attack_frames[min(3, t*4 // 400)]
            if t > 200 and not self.hit_done:
                self.hit_done = True
                self.hit_ready = dist < self.reach + 15
            return  


        if dist > self.reach:
            self.animate(*to_p)
            self.move_dir(to_p, self.speed)

        else:
            self.animate(0,0)
            if now >= self.next_attack:
                self.attack_start = now
                self.hit_done = False  
                self.next_attack = now + random.randint(1200,1500)
class Shuriken:
    def __init__(self, image_path, start, target, speed=8, size=30, spin = 20, point=False, offset=0):
        img = load(image_path)
        img = img.subsurface(img.get_bounding_rect()).copy()
        w, h = img.get_size()
        k = size / max(w, h)
        self.original = pygame.transform.smoothscale(img, (max(1, int(w * k)), max(1, int(h * k))))
        self.image = self.original
        self.pos = pygame.math.Vector2(start)
        d = (pygame.math.Vector2(target)-start) or pygame.math.Vector2(1,0)
        self.vel= d.normalize()*speed
        self.angle = 0
        self.spin = spin
        self.rect = self.image.get_rect(center = start)
        if point:
            self.angle = -self.vel.as_polar()[1] + offset
            self.spin = 0
        self.image = pygame.transform.rotate(self.original, self.angle)
        self.rect = self.image.get_rect(center=start)
    def update(self):
        self.pos += self.vel
        self.angle += self.spin
        self.image = pygame.transform.rotate(self.original, self.angle)
        self.rect = self.image.get_rect(center = self.pos)

    def draw(self, surface):
        surface.blit(self.image, self.rect)

class NinjaBomber(Skeleton):
    
    reach = 60
    min_dist = 55
    PUNCH_TIME = 400
    FUSE_TIME = 1200
    DECAY_TIME = 1500

    def __init__(self, image_path, x,y, speed=3, attack_path="Bomb_Attack.png"):
        super().__init__(image_path, x, y, speed, hp=8)
        sheet = load(attack_path)
        w = sheet.get_width() // 4

        self.attack_frames = [pygame.transform.scale(sheet.subsurface(i*w, 0, w, sheet.get_height()), (64,64)) for i in range(4)]
        self.state = "walk"
        self.state_start = 0
        self.hit_done = True
        self.hit_ready = False
        self.explode_ready = False
        self.offset = pygame.math.Vector2()
        self.charge = 0  # At = circle is empty , at 1 circle is full
        self.last_now = pygame.time.get_ticks()



    def chase(self, target, now):
        to_p = pygame.math.Vector2(target.rect.center) - self.rect.center
        dist = to_p.length()

        t = now -self.state_start
        dt = min(now - self.last_now, 100)

        self.last_now = now
        self.offset = pygame.math.Vector2()
        if self.state == "walk":
            if dist > self.reach:
                self.animate(*to_p)
                self.move_dir(to_p, self.speed)
            else:
                self.animate(*to_p, step=0)
                self.frame_index = 0
                self.state = "punch"
                self.state_start = now
                self.hit_done = False

        elif self.state == "punch":
            self.image = self.attack_frames[self.direction]
            
            if dist >0:
                self.offset = to_p.normalize() * 10 * math.sin(math.pi * min(1, t / self.PUNCH_TIME))
            if t > 200 and not self.hit_done:
                self.hit_done = True
                self.hit_ready = dist < self.reach +15
            if t >= self.PUNCH_TIME:
                self.state = "fuse"
                

        else:
            if dist < EXPLOSION_RADIUS:
                self.charge = min(1, self.charge +dt / self.FUSE_TIME)
            else:
                self.charge = max(0, self.charge -dt / self.DECAY_TIME)



            if self.charge >=1:
                self.explode_ready = True
            elif dist > self.reach:
                self.animate(*to_p)
                self.move_dir(to_p, self.speed)
            else:
                self.animate(0,0)
    def draw(self, surface):
        now = pygame.time.get_ticks()
        img = self.image
        blink = False
        if self.state == "fuse":
            r = int(EXPLOSION_RADIUS * self.charge)
            if r > 0:
                s = pygame.Surface((EXPLOSION_RADIUS * 2, EXPLOSION_RADIUS * 2), pygame.SRCALPHA)
                pygame.draw.circle(s, (220, 0, 0, 110), (EXPLOSION_RADIUS, EXPLOSION_RADIUS), r)
                surface.blit(s, s.get_rect(center=self.rect.center))
            #pygame.draw.circle(surface, (200,0,0), self.rect.center, EXPLOSION_RADIUS, 2)
            blink = math.sin(self.charge **2 * 160) > 0

        if blink or now < self.hurt_until:
            img = img.copy()
            img.fill((200,0,0,0), special_flags=pygame.BLEND_RGB_ADD)
        pos = pygame.math.Vector2(self.rect.center) + self.offset
        surface.blit(img, img.get_rect(center=pos))


class Boss(Skeleton):
    min_dist = 90
    HIT_TIME = 1100
    IDLE_FRAME_TIME = 150
    WALK_FRAME_TIME = 80
    WALK_SPEED =2
    IDLE_TIME = 2000
    CHARGE_TIME = 1200
    CHARGE_FRAME_TIME =200
    ATTACK_FRAME_TIMES= (120,120,120,120, 450)
    QUAKE_FRAME = 4
    QUAKE_GAP= 1100
    phase = 1

    def __init__(self, image_path,x,y, size=186, hp=50,
                 walk_path = "bamboo_walk.png", hit_path="Bamboo_Hit.png",
                 charge_path ="bamboo_charge.png", attack_path = "bamboo_attack.png"):

        def cut(path):
            sheet = load(path)
            h = sheet.get_height()
            return [pygame.transform.scale(sheet.subsurface(i*h, 0,h,h), (size,size))
                    for i in range(sheet.get_width() //h)
        ]

        self.idle_frames = cut(image_path)
        self.walk_frames = cut(walk_path)
        self.hit_frames = cut(hit_path)
        self.charge_frames = cut(charge_path)
        self.attack_frames = cut(attack_path)

        self.image = self.walk_frames[0]
        self.rect = self.image.get_rect(topleft=(x,y))
        self.pos = pygame.math.Vector2(self.rect.center)
        self.speed = 0
        self.hp = hp
        self.max_hp = hp
        self.hurt_until = 0
        self.frame_index = 0
        self.retreating = False
        self.walking = True
        self.state = "idle"
        self.state_start = 0
        self.quake_ready = False
        self.quake_done = True
        self.quakes_left = 0
        self.next_quake = 0

        
    def attack_index(self, t):
        for i, d in enumerate(self.ATTACK_FRAME_TIMES):
            if t <d:
                return i
            t-=d
        return len(self.ATTACK_FRAME_TIMES) -1

    def quake_count(self):
        ratio = self.hp / self.max_hp
        if ratio <= 0.3:
            return 3
        elif ratio <= 0.6:
            return 2
        return 1
    def chase(self,target,now):
        if self.walking:
            to_goal = pygame.math.Vector2(width//2, height //2) - self.pos
            if to_goal.length() <= self.WALK_SPEED:
                self.walking = False
                self.state = "idle"
                self.state_start = now
            else:
                self.move_dir(to_goal, self.WALK_SPEED)
        
        t_state = now - self.state_start
        if not self.walking:
            if self.state == "idle" and t_state > self.IDLE_TIME:
                self.state, self.state_start = "charge",now
            elif self.state == "charge" and t_state >= self.CHARGE_TIME:
                self.state, self.state_start = "attack", now
                self.quake_done = False
            elif self.state == "attack":
                if not self.quake_done and self.attack_index(t_state) >= self.QUAKE_FRAME:
                    self.quake_ready = True
                    self.quake_done = True
                    self.quakes_left = self.quake_count() -1
                    self.next_quake = now + self.QUAKE_GAP
                if t_state >= sum(self.ATTACK_FRAME_TIMES):
                    self.state, self.state_start = "idle", now

        t = now - (self.hurt_until- self.HIT_TIME)
        if self.quakes_left > 0 and now >= self.next_quake:
            self.quake_ready = True
            self.quakes_left -= 1
            self.next_quake = now + self.QUAKE_GAP
        if 0<= t<self.HIT_TIME:
            k = t / self.HIT_TIME
            i = 1 if k < 0.6 else 2
            self.image = self.hit_frames[i]

        
        
        elif self.walking:
            self.image = self.walk_frames[(now // self.WALK_FRAME_TIME)%len(self.walk_frames)]
        elif self.state == "charge":
            self.image = self.charge_frames[(t_state // self.CHARGE_FRAME_TIME) % len(self.charge_frames)]   
        elif self.state =="attack":
            self.image = self.attack_frames[self.attack_index(t_state)]   
        else:
            self.image = self.idle_frames[(now // self.IDLE_FRAME_TIME) % len(self.idle_frames)]
    def draw(self, surface):
        surface.blit(self.image, self.image.get_rect(center=self.rect.center)) 
    @property
    def body(self):
        r = pygame.Rect(0,0,130,150)
        r.center = (self.rect.centerx, self.rect.centery + 18)
        return r
    @property
    def invulnerable(self):
        return self.phase == 1
    @property
    def aura_active(self):
        return self.phase == 1 
particles = []
player = Character("walk.png", 100, 100, speed=5, size = 116, hitbox = 60)
player.rect.center = (width //2, height //2)
player.fpos.update(player.rect.topleft)
player.pos.update(player.rect.center)
body_sheet = load("ninja_attack.png")
katana_sheet = load("Katana.png")
fx_sheet = load("SpriteSheet.png")
fx_frames = [pygame.transform.scale(fx_sheet.subsurface(i*32,0,32,32), (96,96))
             for i in range(5)]
_fx_chache = {}
def fx_frame(i,scale):
    key = (i, scale)
    if key not in _fx_chache:
        s = int(96*scale)
        _fx_chache[key] = pygame.transform.scale(fx_sheet.subsurface(i*32, 0,32,32 ), (s,s))
    return _fx_chache[key]
FX_FRAME_TIME = 50
slash_fx = []
ATTCK_SCALE = 116 / 32

attack_animation = []
for c in range(4):
    col = []
    for r in range(4):
        canvas = pygame.Surface((64,64), pygame.SRCALPHA)
        canvas.blit(body_sheet, (16, 16), (c*32, r*32, 32,32))
        canvas.blit(katana_sheet, (0,0), (c*64, r * 64, 64,64))
        col.append(pygame.transform.scale(canvas, (int(64*ATTCK_SCALE),)*2))
    attack_animation.append(col)


jump_sheet = load("Jump.png")
jw, jh = jump_sheet.get_width() //3, jump_sheet.get_height() // 4
_jump_cells = [pygame.transform.scale(jump_sheet.subsurface(c*jw, r*jh, jw, jh), (116,116))
               for r in range(4) for c in range(3)
               ]

JUMP_FRAMES ={
    0:[_jump_cells[i] for i in (0,3,6)], 
    1:[_jump_cells[i] for i in (1,4,9)],
    2:[_jump_cells[i] for i in (2,7,10)],
    3:[_jump_cells[i] for i in (5,8,11)]
}
JUMP_TIME = 600
JUMP_COOLDOWN = 400
JUMP_HEIGHT = 70
jump_start = -1000
jump_dir = 0
weapon= 1
KATANA_FRAMES =[120, 60, 70, 100]
KATANA_TIME = sum(KATANA_FRAMES)
KATANA_COOLDOWN = 450
KATANA_ARC = 60
KATANA_DAMAGE = 3
KATANA_REACH = 120
SHURIKEN_DAMEGE = 0.5
SHURIKEN_COOLDOWN = 450
quake_sound = load_sound("explosion5.wav", 1)
slash_sound = load_sound("Slash.wav", 0.8)
shuriken_sound = load_sound("Whoosh.wav", 0.8)
heal_sound = load_sound("Heal2.wav",0.8)
hit_sound_monkey = load_sound("Hit9.wav", 0.8)
hit_sound_skleleton = load_sound("Hit5.wav", 0.8)
hit_sound_bomba = load_sound("Hit1.wav", 0.8)
game_over_sound = load_sound("GameOver4.wav", 1)
impact_sound = load_sound("impact5.wav", 0.8)
explosion_sound = load_sound("explosion4.wav", 0.9)
fuse_sound = load_sound("fuse.ogg", 0.7)
slash_start = -1000
slash_hit_done = True
slash_dir = pygame.math.Vector2(1,0)
slash_dir_index = 0
queued_swing = None
enemies = []

wave = 0
wave_pause =0 
screen_border = screen.get_rect()#

# i fist tried using the background sprite sheet, but it looked bad
SAND = (255, 173, 93)
DOT = (230, 124, 68)
PX = 4

sand_bg = pygame.Surface((width, height)) 
sand_bg.fill(SAND)

for _ in range(70):
    x = random.randrange(0, width - 2*PX)
    y = random.randrange(0, height - 2*PX)
    if random.random() < 0.5:
        spots = ((x,y)), (x + PX, y + PX)
    else:
        spots = ((x + PX, y),(x,y + PX))

    for sx,sy in spots:
        pygame.draw.rect(sand_bg, DOT, (sx,sy, PX, PX))
sand_bg = sand_bg.convert()
shurikens = []
bones = []
hurt_until = 0

last_shot = 0
MAX_HP = 122
player_hp = MAX_HP
pygame.font.init()
EXPLOSION_RADIUS=100
QUAKE_RADIUS = 650
QUAKE_DAMAGE = 15
QUAKE_RING_TIME = 1300
SHAKE_TIME = 600
SHAKE_STRENGTH = 10
quakes = []
shake_until = 0
EXPLOSION_DAMAGE = 8
PUNCH_DAMAGE = 1
AURA_RADIUS = 150
AURA_WARN = 60
AURA_DAMAGE = 10
AURA_TICK = 600
AURA_PULSE_TIME =500
AURA_DARK_SAFE= (55,100,55)
AURA_DARK_HOT = (140,20,20)
AURA_LIGHT_SAFE = (150,190,80)
AURA_LIGHT_HOT = (255, 30, 30)
aura_pulses = []
aura_danger_level = 0.0
AURA_R = AURA_RADIUS // PX
AURA_S = AURA_R * 2 + 4
aura_next_tick = 0
EXPLOSION_FRAME_TIME = 70
explosion_sheet = load("Explosion_SpriteSheet.png")
explosion_frames = [pygame.transform.scale(explosion_sheet.subsurface(i*40, 0,40,40),(240,240)) for i in range(9)]
explosions = []
font = pygame.font.Font("Silkscreen-Regular.ttf",36)
big_font = pygame.font.Font("Silkscreen-Regular.ttf",60)
HIGHSCORE_FILE = "highscore.txt"
def load_highscore():
    try:
        with open(HIGHSCORE_FILE) as f:
            return int(f.read().strip())
    except(OSError, ValueError):
        return 0
    



def save_highscore(value):
    try:
        with open(HIGHSCORE_FILE, "w") as f:
            f.write(str(value))
    except OSError:
        pass
heart_img = pygame.transform.scale(load("Heart.png"), (36,32))
FACE_SIZE = 76
face_img = pygame.transform.scale(load("Faceset.png"), (FACE_SIZE, FACE_SIZE))
boss_face_img = pygame.transform.scale(load("bamboo_face.png"), (FACE_SIZE, FACE_SIZE))
BAR_X = 20 + FACE_SIZE 
BAR_Y , BAR_W, BAR_H = 15, 170, 76
hearts = []
HEART_DROP_CHANCE = 0.33
HEART_HEAL = 8
HEART_LIFETIME = 8000
score = 0
highscore = load_highscore()
new_record = False
hit_sheet = load("Hit.png")
hs = hit_sheet.get_width() // 4
hit_frames = [[pygame.transform.scale(hit_sheet.subsurface(c*hs, r*hs, hs, hs), (116, 116))
              for r in range(hit_sheet.get_height() //hs)]
              for c in range(4)]
HIT_FRAME_TIME = 300

dead_sheet = load("Dead.png")
dead_frames = [pygame.transform.scale(dead_sheet.subsurface(0, i*32, 32,32 ), (116,116)) for i in range(2)]
dead_start = None
DEAD_FRAME_TIME = 600
POPUP_DELAY = len(hit_frames[0]) * HIT_FRAME_TIME + len(dead_frames) * DEAD_FRAME_TIME + 700
restart_btn = pygame.Rect(0,0,320,70)
restart_btn.center = (width // 2, 530)
quit_btn = pygame.Rect(0,0,320, 70)
quit_btn.center = (width // 2, 620)
ENEMY_GAP = 64
PLAYER_GAP=67
def seperate(a,b, min_d, share = 0.5): # this took again way too long
    pa = pygame.math.Vector2(a.pos)
    pb = pygame.math.Vector2(b.pos)if hasattr(b, "pos") else pygame.math.Vector2(b.rect.center)
    d = pa -pb
    dist = d.length()
    if dist>= min_d:
        return
    if dist == 0:
        d, dist = pygame.math.Vector2(1,0).rotate(random.uniform(0,360)), 1
    push = d / dist * (min_d - dist)
    a.pos = pa + push * share
    a.rect.center = (round(a.pos.x), round(a.pos.y))
    if share <1:
        b.pos = pb - push * (1 - share)
        b.rect.center = (round(b.pos.x), round(b.pos.y))
def push_player_out(box):#fix for the bug where the player gets into the boss body
    if not player.rect.colliderect(box):
        return True
    r = player.rect
    options = [
        (r.right - box.left, -(r.right - box.left), 0), #push left
        (box.right - r.left, box.right - r.left, 0), # pish right
        (r.bottom - box.top, 0, -(r.bottom - box.top)),
        (box.bottom - r.top,0,box.bottom -r.top),
    ]
    options.sort(key=lambda i:i[0])
    for _, mx, my in options:
        moved = r.move(mx, my)
        if screen_border.contains(moved):
            player.rect.topleft = moved.topleft
            player.fpos.update(player.rect.topleft)
            player.pos.update(player.rect.center)
            return True
    return False # If player is stuck at the border
def hurt_enemy(e, dmg, now):
    global score 
    e.hp -= dmg
    e.hurt_until =  now +(Boss.HIT_TIME if isinstance (e,Boss)else 200)
    if isinstance(e, Ninja):
        hit_sound_monkey.play()
    elif isinstance(e, NinjaBomber):
        hit_sound_bomba.play()
    elif isinstance(e, Skeleton):
        hit_sound_skleleton.play()
    
    if e.hp <= 0:
        
        score += 10 if isinstance(e, (Ninja, NinjaBomber)) else 5
        if random.random() < HEART_DROP_CHANCE:
            hearts.append([heart_img.get_rect(center=e.rect.center), now])
        #colors = [(150,90,90), (130,200,240)] if isinstance(e,Ninja) else [(120,130,125), (30,30,30)]
        if isinstance(e, NinjaBomber):
            colors = [(60,60,70), (230,120,40)]
        elif isinstance(e, Ninja):
            colors = [(150,90,90), (130, 200,240)]
        else:
            colors = [(120, 130, 125),(30,30,30) ]
        for i in range(25):
            v = pygame.math.Vector2(random.uniform(1,5), 0).rotate(random.uniform(0, 360))
            particles.append([pygame.math.Vector2(e.rect.center), v, random.randint(20,40), random.choice(colors)])
        enemies.remove(e)

# RIP aura snap you didnt deserve your fate :(
#def aura_snap(v): 
    #return int(v) // PX*PX

def aura_mix(a,b,t):
    return tuple(int(a[i]+ (b[i] -a[i]) *t)for i in range(3))
def aura_danger(boss):
    d = math.dist(player.rect.center, boss.body.center) -player.rect.width /2
    return max(0.0, min(1.0, (AURA_RADIUS + AURA_WARN -d ) / AURA_WARN))
DEFLECT_COUNT = 8
DEFLECT_COLORS = [(240, 240,220), (170,200,100)]
def deflect_fx(pos):
    for _ in range(DEFLECT_COUNT):
        speed = random.uniform(1,4)
        angle = random.uniform(0,360) 
        movement = pygame.math.Vector2(speed,0).rotate(angle)
        lasting = random.randint(10,20)
        color = random.choice(DEFLECT_COLORS)
        particles.append([pygame.math.Vector2(pos), movement,  lasting, color])
def katana_swing(aim, now):
    global slash_start, slash_dir, slash_dir_index , slash_hit_done  
    d = pygame.math.Vector2(aim) - player.rect.center
    if d.length() ==0:
        d = pygame.math.Vector2(1,0) 
    slash_dir = d.normalize()
    slash_start = now
    slash_hit_done = False   
    if abs(d.y) > abs(d.x):
        slash_dir_index = 0 if d.y > 0 else 1
    else:
        slash_dir_index = 3 if d.x > 0 else 2
    slash_sound.play()
def katana_hit(now): # i had topchange this after I added the Boss
    for e in enemies[:]:
        box = getattr(e, "body",e.rect)

        px, py = player.rect.center
        nearest = pygame.math.Vector2(
            max(box.left, min(px, box.right)),
            max(box.top, min(py, box.bottom))
        )
        to_e = nearest - player.rect.center

        if to_e.length() == 0:
            diff = 0

        else:
            diff = (to_e.as_polar()[1] -slash_dir.as_polar()[1] +180) %360 -180
        

        if to_e.length() < KATANA_REACH and abs(diff) <= KATANA_ARC :
            is_boss = isinstance(e, Boss)
            fx_pos = nearest.lerp(pygame.math.Vector2(box.center), 0.5) if is_boss else nearest
            slash_fx.append([fx_pos, now, slash_dir.as_polar()[1], 2.2 if is_boss else 1 ])
            hurt_enemy(e, KATANA_DAMAGE, now)

MAX_ENEMIES = 8
BOSS_ONLY = True
def spawn_wave(n):
    if BOSS_ONLY:
        boss = Boss("bamboo_idle.png", width //2 - 93 , 150)
        while True:
            boss.rect.center = (random.randint(100, width-100), random.randint(100, height -100))
            if math.dist(boss.rect.center, player.rect.center) > 350:
                break
        boss.pos = pygame.math.Vector2(boss.rect.center)
        enemies.append(boss)
        return 
    n = min(n,5)
    total = min(MAX_ENEMIES, 1 +2*n)
    ninjas = min(n, total // 3)
    ninjas = max(1, ninjas)
    skeletons = total - ninjas
    bombers = n //2
    skeletons = max(0, skeletons -bombers)

    new = [Skeleton("Skeleton_SpriteSheet.png",0,0, speed =3) for _ in range(skeletons)]
    new += [Ninja("monkey_walk.png",0, 0, speed =4) for _ in range(ninjas)]
    new += [NinjaBomber("Bomb_Walk.png", 0,0, speed=3)for _ in range(bombers)]

    for i,e in enumerate(new):
        while True:
            e.rect.center = (random.randint(40, width -40), random.randint(40, height-40))
            if math.dist(e.rect.center, player.rect.center) > 350:
                break

        e.pos = pygame.math.Vector2(e.rect.center)    
        e.side = random.choice((1, -1))
        e.attack_range += (i % 3) * 80
        if type(e) is Skeleton:
            e.next_throw = pygame.time.get_ticks() + random.randint(1000,3500)
        enemies.append(e)

def reset_game():
    global player_hp, score, wave, wave_pause, dead_start, new_record
    global hurt_until, slash_start, slash_hit_done, last_shot, queued_swing, shake_until, current_music
    global jump_start, aura_next_tick
    
    aura_next_tick=0
    aura_pulses.clear()
    jump_start = -1000
    player_hp = MAX_HP
    shake_until = 0
    score = 0
    wave = 0
    wave_pause = 0
    queued_swing = None
    dead_start = None
    new_record = False
    hurt_until = 0
    slash_start = -1000
    slash_hit_done = True
    last_shot = 0
    enemies.clear()
    shurikens.clear()
    bones.clear()
    particles.clear()
    hearts.clear()
    explosions.clear()
    slash_fx.clear()
    quakes.clear()
    current_music= None
    play_music(MUSIC_NORMAL)


    player.rect.center = (width //2, height //2)
    player.fpos.update(player.rect.topleft)
    player.pos.update(player.rect.center)
    
def draw_button(rect, text, mouse, active =True):
    hover = rect.collidepoint(mouse)
    if not active:
        fill = (90,45,30)
    elif hover:
        fill = (190, 40, 20)
    else:
        fill = (120,50,30)

    pygame.draw.rect(screen, fill, rect, border_radius=12)
    pygame.draw.rect(screen, (255,240,200), rect, 3, border_radius=12)
    label = font.render(text, True, (255, 240,200))
    screen.blit(label, label.get_rect(center=rect.center))

menu_characters= [
    Character("walk.png",0,0, size=160),
    Character("Skeleton_SpriteSheet.png", 0,0, size=90),
    Character("monkey_walk.png", 0,0, size=90),
    Character("Bomb_Walk.png", 0,0, size=90)
]
def main_menu():
    global music_on, sounds_on
    small_font = pygame.font.Font("Silkscreen-Regular.ttf", 32)
    page ="main"
    dragging = False
    slider = pygame.Rect(0,0,396,8)
    slider.center = (width //2, 350)

    def slot(i):
        rect = pygame.Rect(0,0,420,60)
        rect.center = (width //2, 350 +80 *i)
        return rect
    
    def current_buttons():
        if page == "main":
            items = [("Start Game", True), ("Settings", True),("Quit Game", True) ]
            first = 0
        else:
            items = [(f"Music: {'ON' if music_on else 'OFF'}", music_on),
                     (f"Sounds: {'ON' if sounds_on else 'OFF'}", sounds_on),
                     ("Back", True)]

            first = 1
        return[(slot(first +i), text, active) for i, (text,active)in enumerate(items)]

    while True:
        faulthandler.dump_traceback_later(5)
        mouse = pygame.mouse.get_pos() 
        for event in pygame.event.get():
            if event.type == QUIT:
                return False

            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    if page == "main":
                        return False
                    page = "main"
                    dragging = False
                elif event.key in (K_RETURN, K_SPACE) and page == "main":
                    return True

            if event.type == MOUSEBUTTONDOWN and event.button ==1:
                if page == "settings" and slider.inflate(0,40).collidepoint(event.pos):
                    dragging = True
                    set_master_volume((event.pos[0] - slider.left) / slider.width)
                clicked =next((i for i, (rect, _, _) in enumerate(current_buttons())
                                if rect.collidepoint(event.pos)), None)

                if page == "main":
                    if clicked == 0:
                        return True
                    elif clicked ==1:
                        page = "settings"
                    elif clicked ==2:
                        return False  

                else:
                    if clicked ==0:
                        music_on = not music_on
                        apply_volumes()
                    elif clicked==1:
                        sounds_on = not sounds_on
                        apply_volumes()
                    elif clicked ==2:
                        page="main"
                        dragging = False


            if event.type == MOUSEBUTTONUP and event.button ==1:
                dragging = False
            if event.type ==MOUSEMOTION and dragging:
                set_master_volume((event.pos[0] - slider.left) / slider.width)

        t = pygame.time.get_ticks()
        bobby = int(math.sin(t/400)*6)
        screen.blit(sand_bg, (0,0))



        for i, walker in enumerate(menu_characters):
            frame = walker.frames[3][(t//120 + i) % 4]
            x = (t //6 - i * 220) % (width+320) -160
            screen.blit(frame, (x,height -40 -frame.get_height()))
        if page == "main":
            title,subtitle = "Hypergamie Dash", f"Highscore: {highscore}"
        else:
            title, subtitle = "Settings", f"Volume: {int(master_volume * 100)}%"
        title_surf = big_font.render(title, True, (255,240,200))
        shadow_surf = big_font.render(title, True, (120,50,30))
        title_rect= title_surf.get_rect(center=(width //2, 150 + bobby))
        screen.blit(shadow_surf, title_rect.move(6,6))
        screen.blit(title_surf, title_rect)

        sub_surf = small_font.render(subtitle, True, (120,50,30))
        screen.blit(sub_surf, sub_surf.get_rect(center=(width//2, 236)))
        if page =="settings":
            pygame.draw.rect(screen, (120,50,30), slider, border_radius=4)
            knob_x = slider.left + int(slider.width * master_volume)
            pygame.draw.rect(screen, (120,50,30), (knob_x -12, slider.centery -16,24,32))
            pygame.draw.rect(screen, (255,240,200), (knob_x -8, slider.centery -12,16,24))


        for rect, text, active in current_buttons():
            draw_button(rect, text, mouse, active)
        pygame.display.flip()
        clock.tick(FPS)
running = main_menu()
if running:
    #pygame.display.toggle_fullscreen()
    play_music(MUSIC_NORMAL)
while running:
    faulthandler.dump_traceback_later(5)

    now =pygame.time.get_ticks()

    if player_hp <= 0 and dead_start is None:
        dead_start = now
        pygame.mixer.music.fadeout(400)
        shurikens.clear()
        slash_hit_done = True
        wave_pause = 0
        game_over_sound.play()
        if score > highscore:
            highscore = score
            new_record = True
            save_highscore(highscore)
    popup_visible = dead_start is not None and now - dead_start > POPUP_DELAY
    

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if event.type == KEYDOWN and event.key == K_F11:
            pygame.display.toggle_fullscreen()


        if event.type == KEYDOWN and event.key == K_ESCAPE:
            pygame.mixer.music.pause()
            fuse_sound.stop() 
            if not main_menu():
                running = False
            else:
                if score > highscore:
                    highscore = score
                    save_highscore(highscore)
                reset_game()
        if event.type == KEYDOWN and event.key == K_1:
            weapon = 1
        if event.type == KEYDOWN and event.key == K_2 :
            weapon = 2
        if event.type == KEYDOWN and event.key == K_SPACE and player_hp >0 and any(isinstance(e, Boss) for e in enemies) and now-jump_start > JUMP_TIME + JUMP_COOLDOWN:  
            jump_start = now
            jump_dir = player.direction
        if event.type == KEYDOWN and event.key in (K_r, K_RETURN) and popup_visible:
            reset_game()

        if event.type == MOUSEBUTTONDOWN and event.button ==1:
            if player_hp<=0:
                if popup_visible:
                    if restart_btn.collidepoint(event.pos):
                        reset_game()

                    elif quit_btn.collidepoint(event.pos):
                        running = False
            elif weapon ==1 and now - last_shot > SHURIKEN_COOLDOWN:
                last_shot = now
                shurikens.append(Shuriken("Shuriken.png", player.rect.center, event.pos))
                shuriken_sound.play()
            elif weapon == 2:
                if now - slash_start > KATANA_COOLDOWN:
                    katana_swing(event.pos, now)
                    queued_swing = None
                else:
                    queued_swing = (event.pos, now)


    keys = pygame.key.get_pressed()
    dx, dy = 0, 0

    if keys[K_LEFT] or keys[K_a]:
        dx -= 1
    if keys[K_RIGHT] or keys[K_d]:
        dx += 1
    if keys[K_UP] or keys[K_w]:
        dy -= 1
    if keys[K_DOWN] or keys[K_s]:
        dy += 1

    if dx and dy:
        dx *= 0.7071  # 1 / sqrt(2)
        dy *= 0.7071

    dx *= player.speed
    dy *= player.speed

    if player_hp <= 0:
        dx = dy = 0

    screen.blit(sand_bg, (0,0))
    for q in quakes[:]:
        p= (now -q[1]) / QUAKE_RING_TIME
        if p>=1:
            quakes.remove(q)
        else:
            
            pygame.draw.circle(screen, (110,60,30), q[0], int(QUAKE_RADIUS *p),
                                max(2, int(12*(1-p))))
    
    for mx, my  in ((dx,0), (0,dy)):
        old = player.rect.copy()
        player.move(mx,my, screen_border)
        for e in enemies:
            if isinstance(e, Boss):
                box = e.body
                #player can no longer walk into the boss . In case he is already deep inside of him(PAUSE, that sounds freaky), he can only move away
                if player.rect.colliderect(box) and (not old.colliderect(box) or math.dist(player.rect.center, e.body.center) < math.dist(old.center, e.body.center)):
                    player.rect = old
                    player.fpos.update(old.topleft)
                    break
                continue
            d_new = math.dist(player.rect.center, e.rect.center)
            if d_new < getattr(e, "min_dist", PLAYER_GAP) and d_new < math.dist(old.center, e.rect.center):
                player.rect = old
                player.fpos.update(old.topleft)
                break
    player.animate(dx, dy)
    player.pos.update(player.rect.center)
    
    if queued_swing and now - slash_start > KATANA_COOLDOWN:
        pos, t = queued_swing
        queued_swing = None
        if now - t < 250:
            katana_swing(pos, now)
    t_slash = now - slash_start
    if t_slash < KATANA_TIME:
        if not slash_hit_done and t_slash >= KATANA_FRAMES[0]:
            slash_hit_done = True
            katana_hit(now)
        t = t_slash
        for f, dur, in enumerate(KATANA_FRAMES):
            if t < dur:
                break
            t -= dur
        player.image = attack_animation[slash_dir_index][f]
    jumping = player_hp > 0 and 0  <= now - jump_start < JUMP_TIME
    boss = next((e for e in enemies if isinstance(e, Boss)), None)
    if boss and boss.aura_active:
        c = AURA_S // 2                                   
        aura = pygame.Surface((AURA_S, AURA_S), pygame.SRCALPHA)
        aura_danger_level = aura_danger(boss)
        if aura_danger_level >= 1 and player_hp > 0 and not jumping and now >= aura_next_tick:
            aura_pulses.append(now)
            aura_next_tick = now + AURA_TICK
            hurt_until = now + 200#
            player_hp = max(0,player_hp - AURA_DAMAGE)
            impact_sound.play()

        if not aura_pulses:
            aura_pulses.append(now)
        color = aura_mix(AURA_LIGHT_SAFE, AURA_LIGHT_HOT, aura_danger_level)
        for pt in aura_pulses[:]: # iterate over a copy, we remove entries inside the loop
            k = (now - pt) / AURA_PULSE_TIME # 0.0 = start to 1.0 = end
            if k >= 1:
                aura_pulses.remove(pt)
            elif int(AURA_R * k) > 0:
                    pygame.draw.circle(
                    aura,
                    (*color, int(255 * (1 - k * k))),  
                    (c, c),
                    int(AURA_R * k),
                    1,
                )
        
        pygame.draw.circle(aura, (*color, 255), (c,c), AURA_R, 1)
        big = AURA_S * PX   
                              
        aura = pygame.transform.scale(aura, (big, big))   
        bx, by = boss.body.center
        screen.blit(aura, (bx - big // 2, by - big // 2))


    lift = 0
    if jumping:
        p = (now -jump_start) / JUMP_TIME
        lift = JUMP_HEIGHT *4*p*(1-p)
        frames = JUMP_FRAMES[jump_dir]
        player.image = frames[min(len(frames) -1, int(p*len(frames)))]
        shaddow = pygame.Surface((60,24), pygame.SRCALPHA)
        pygame.draw.ellipse(shaddow, (0,0,0,90), shaddow.get_rect())
        screen.blit(shaddow, shaddow.get_rect(center=(player.rect.centerx,player.rect.bottom )))

    if player_hp <= 0 and dead_start is not None:
        #dead_start = now
        t = now - dead_start
        hit_total = len(hit_frames[0]) * HIT_FRAME_TIME
        if t < hit_total:
            img = hit_frames[player.direction][t // HIT_FRAME_TIME]
        else:
            img = dead_frames[min(len(dead_frames) -1, (t-hit_total) // DEAD_FRAME_TIME)]
        screen.blit(img, img.get_rect(center = player.rect.center))

    elif now < hurt_until:
        img = player.image.copy()
        img.fill((200, 0,0,0), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(img, img.get_rect(center =( player.rect.centerx, player.rect.centery - lift)))
    else:
        player.draw(screen, lift)


    if not enemies and wave_pause ==0 and player_hp >0:
        wave_pause = now +1500
    if wave_pause and now >= wave_pause:
        wave += 1
        spawn_wave(wave)
        wave_pause = 0
    if player_hp >0:
        boss_alive = any(isinstance(e, Boss) for e in enemies)
        play_music(MUSIC_BOSS if boss_alive else MUSIC_NORMAL)
    for e in enemies:
        e.old_center = e.rect.center

    for a in (enemies if player_hp >0 else []):
        a.chase(player, now)
        if isinstance(a, Ninja) and a.hit_ready:
            hurt_until = now +200
            player_hp = max(0, player_hp -2)
            impact_sound.play()
            a.hit_ready = False
        if isinstance(a, NinjaBomber) and a.hit_ready:
            hurt_until = now +200
            player_hp = max(0, player_hp - PUNCH_DAMAGE)
            impact_sound.play()
            a.hit_ready = False
    for b in [e for e in enemies if isinstance(e, Boss) and e.quake_ready]:
        b.quake_ready = False
        center = b.body.center
        quakes.append([center, now, False])
        shake_until = now +SHAKE_TIME
        quake_sound.play()
        for _ in range(40):
            v = pygame.math.Vector2(random.uniform(2,8),0).rotate(random.uniform(0,360))
            particles.append([pygame.math.Vector2(center), v, random.randint(20,40),
                              random.choice([(150,90,50), (110,60,30),(110,60,30), (190,130,80) ])])

    for q in quakes:
        if q[2] or player_hp <=0:
            continue
        r = QUAKE_RADIUS *(now - q[1]) / QUAKE_RING_TIME
            
        if  r>= math.dist(q[0], player.rect.center) - player.rect.width /2:
            q[2] = True
            if not jumping:
                hurt_until = now +200
                player_hp = max(0, player_hp - QUAKE_DAMAGE)
                impact_sound.play()

    for a in [e for e in enemies if getattr(e, "explode_ready", False)]:
        enemies.remove(a)
        explosions.append([a.rect.center, now])
        if player_hp > 0 and math.dist(a.rect.center, player.rect.center) < EXPLOSION_RADIUS:
            hurt_until = now +200
            player_hp = max(0, player_hp - EXPLOSION_DAMAGE)
            explosion_sound.play()
       

    charging = player_hp>0 and any(
        isinstance(e, NinjaBomber) and e.state == "fuse" and e.charge >0
        for e in enemies)
    if charging and fuse_sound.get_num_channels() ==0:
        fuse_sound.play(-1)
    elif not charging:
        fuse_sound.stop()
    for _ in range(3):
        for i, a in enumerate(enemies):
            for b in enemies[i+1:]:
                seperate(a,b, ENEMY_GAP)

        for a in enemies:
            if not isinstance(a, Boss):
                seperate(a,player, getattr(a, "min_dist", PLAYER_GAP),share=1)
            before = a.rect.center
            a.rect.clamp_ip(screen_border)

            if a.rect.center != before:
                a.pos = pygame.math.Vector2(a.rect.center)

    for b in [e for e in enemies if isinstance (e, Boss)]:
        if not push_player_out(b.body):
            b.rect.center = b.old_center
            b.pos = pygame.math.Vector2(b.rect.center)
            push_player_out(b.body)


    for a in enemies:
        moved = pygame.math.Vector2(a.rect.center).distance_to(a.old_center)
        a.still = a.still +1 if moved < a.speed * 0.5 else 0
        if a.still >8 and a.frame_index !=0:
            a.animate(0,0)
    for e in enemies:
        e.draw(screen)
        if not isinstance(e, Boss):
            pygame.draw.rect(screen, (0,200,0) if getattr(e, "retreating", False) else (255,0,0), e.rect, 1)

        if isinstance(e, Boss):
            pygame.draw.rect(screen, (0,120,255), e.body, 1)

    for fx in slash_fx[:]:
        i = (now - fx[1]) // FX_FRAME_TIME
        if i >= len(fx_frames):
            slash_fx.remove(fx)
        else:
            img = pygame.transform.rotate(fx_frame(i, fx[3]), -fx[2])
            screen.blit(img, img.get_rect(center=fx[0]))

    #if t_slash < KATANA_TIME:
        #img = pygame.transform.rotate(slash_img, -slash_dir.as_polar()[1])
       # screen.blit(img, img.get_rect(center=player.rect.center + slash_dir * 60))
    for e in enemies:
        
        if player_hp > 0 and type(e) is Skeleton and now > e.next_throw and math.dist(e.rect.center, player.rect.center) < e.attack_range + 40:
            # i really hate the way the bone looks btw, I have tried everything :(
            bones.append(Shuriken("bone.png", e.rect.center, player.rect.center,6,45, point=True, offset=-55)) 
            e.next_throw = now +random.randint(1000,2500)

    for bo in bones[:]:
        bo.update()
        if player.rect.colliderect(bo.rect):
            hurt_until = now +200
            player_hp = max(0, player_hp -1)
            impact_sound.play()
            bones.remove(bo)
        elif not screen_border.colliderect(bo.rect):
            bones.remove(bo)
        else:
            bo.draw(screen)

    for h in hearts[:]:
        rect, born = h
        if now - born > HEART_LIFETIME:
            hearts.remove(h)
        elif 0 < player_hp < MAX_HP and player.rect.colliderect(rect):
            player_hp = min(MAX_HP, player_hp + HEART_HEAL)
            heal_sound.play()
            hearts.remove(h)
        else:
            s = int(rect.width +3 * math.sin(now/560))

            heart = pygame.transform.scale(
                heart_img,
                (s, int(s * heart_img.get_height() / heart_img.get_width()))
            )

            screen.blit(heart, heart.get_rect(center=rect.center))


    for sh in shurikens[:]:
        sh.update()
        if boss and boss.aura_active and math.dist(sh.rect.center, boss.body.center) <= AURA_RADIUS:
            deflect_fx(sh.rect.center)
            shurikens.remove(sh)
            continue
        hit = sh.rect.collidelist([getattr(e, "body", e.rect)  for e in enemies])

        if hit != -1:
            hurt_enemy(enemies[hit],SHURIKEN_DAMEGE,now)
            
            shurikens.remove(sh)
        
        elif not screen_border.colliderect(sh.rect):
            shurikens.remove(sh)
        else:
            sh.draw(screen)

    for p in particles[:]:
        p[0] += p[1]
        p[1]  *= 0.9
        p[2] -=1
        if p[2] <= 0:
            particles.remove(p)

        else:
            pygame.draw.rect(screen, p[3], (p[0].x, p[0].y, 6,6)) 

    boss = next((e for e in enemies if isinstance(e, Boss)), None)
    if boss is None:
        wave_text = font.render(f"Wave {wave}", True, (0,0,0))
        screen.blit(wave_text, (width - wave_text.get_width() -20,15))
    for ex in explosions[:]:
        i = (now - ex[1]) // EXPLOSION_FRAME_TIME
        if i >= len(explosion_frames):
            explosions.remove(ex)
        else:
            screen.blit(explosion_frames[i], explosion_frames[i].get_rect(center=ex[0]))
    if wave_pause:
        progress = min(1, max(0, 1 - (wave_pause - now )/1500)) # grows during pause

        if progress < 0.5:
            p = progress / 0.5
            scale = 0.3 + 0.9 * p
            alpha = 255

        else:
            p = (progress - 0.5) / 0.5
            scale = 1.2 - 0.4 * p
            alpha = int(255 * (1-p))

        big = big_font.render(f"Wave {wave +1}", True, (0,0,0))
        big =  pygame.transform.smoothscale(
            big,
            (max(1, int(big.get_width()*scale)), max(1, int(big.get_height() * scale)))
        )
        big.set_alpha(alpha)
        screen.blit(big, big.get_rect(center=(width //2, height // 2)))
    x = 20
    for i, name in ((1,"1 Shuriken"), (2,"2 Katana")):
        label = font.render(name, True, (200,0,0) if weapon == i else(150,150,150))
        screen.blit(label, (x, height -55))
        x+= label.get_width() + 40


    screen.blit(face_img, (20,15)) # there wasnt one for the actual ninja so I used something simillar from the package
    pygame.draw.rect(screen, (60,0,0), (BAR_X, BAR_Y, BAR_W, BAR_H))
    
    ratio = player_hp / MAX_HP
    color = (200,0,0) if ratio <0.3 else (220, 180,0) if ratio < 0.6 else (0,180,0)
    fill_w = int(BAR_W * ratio)
    if fill_w > 0:
        pygame.draw.rect(screen, color, (BAR_X, BAR_Y, fill_w, BAR_H))
    pygame.draw.rect(screen, (0,0,0), (BAR_X, BAR_Y, BAR_W, BAR_H), 2)


    if boss:
        score_text = font.render(f"Boss Fight", True, (0,0,0))
    else:
        score_text = font.render(f"Score: {score}", True, (0,0,0))
    screen.blit(score_text, score_text.get_rect(center=(width//2,30)))
    
    if boss:
        bx = width- BAR_X  -BAR_W
        screen.blit(boss_face_img, (width -20 - FACE_SIZE, 15))
        pygame.draw.rect(screen, (60,0,0), (bx, BAR_Y, BAR_W, BAR_H))
        b_ratio = max(0, boss.hp) / boss.max_hp
        b_color = (200,0,0) if b_ratio <0.3 else (220,180,0) if b_ratio <0.6 else(0,180,0)
        b_w = int(BAR_W * b_ratio)

        if b_w > 0:
            pygame.draw.rect(screen, b_color, (bx + BAR_W - b_w, BAR_Y, b_w, BAR_H))
        pygame.draw.rect(screen, (0,0,0), (bx, BAR_Y, BAR_W, BAR_H), 2)
    if player_hp <= 0 and popup_visible:
        overlay = pygame.Surface((width, height), pygame.SRCALPHA)#
        overlay.fill((0,0,0,170))
        screen.blit(overlay, (0,0))
        title = big_font.render("Game Over", True, (200, 0, 0))
        screen.blit(title, title.get_rect(center=(width // 2, 250)))
        s = font.render(f"Score: {score}", True, (255,255,255))
        screen.blit(s,s.get_rect(center=(width//2, 360)))
        h = font.render(f"Highscore: {highscore}" + (" NEW" if new_record else ""), True, (255,255,255))
        screen.blit(h, h.get_rect(center=(width//2, 410))) 
        mouse = pygame.mouse.get_pos()

        for btn, label in ((restart_btn, "Try Again"), (quit_btn, "Quit Game")):
            pygame.draw.rect(screen, (200,0,0) if btn.collidepoint(mouse) else (40,40,40) ,btn, border_radius = 12)
            pygame.draw.rect(screen, (255,255,255), btn, 2, border_radius=12)
            t = font.render(label, True, (255,255,255))
            screen.blit(t, t.get_rect(center=btn.center))

    if now < shake_until:
        amp = int(SHAKE_STRENGTH*(shake_until -now) / SHAKE_TIME)
        if amp >0:
            snap = screen.copy()
            screen.fill(SAND)
            screen.blit(snap, (random.randint(-amp,amp), random.randint(-amp,amp )))
    pygame.display.flip()
    clock.tick(FPS) 
      
if score >highscore: # added this for the case if someone does not loose but quits the game
    save_highscore(score)
  
  
pygame.quit()

sys.exit()