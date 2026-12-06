import asyncio
import sys
import pygame
import random
import math
import struct
import os
import tempfile
WEB = sys.platform == 'emscripten'
pygame.init()
try: pygame.mixer.init()
except pygame.error: pass
# ---- SMOOTH: cache fonts and overlays so they are not recreated every frame ----
_font_cache={}
def F(size):
    size=int(size)
    f=_font_cache.get(size)
    if f is None:
        f=pygame.font.Font(None,size); _font_cache[size]=f
    return f
_overlay_cache={}
def overlay(color,alpha):
    key=(color,alpha)
    s=_overlay_cache.get(key)
    if s is None:
        s=pygame.Surface((W,H)); s.fill(color); s.set_alpha(alpha); _overlay_cache[key]=s
    return s
def save_wav(filename, data, rate=22050):
    # writes a mono 16-bit WAV by hand (the web version of Python has no "wave" module)
    pcm=b''.join(struct.pack('<h', int(max(-32768,min(32767,v)))) for v in data)
    header=struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36+len(pcm), b'WAVE', b'fmt ', 16, 1, 1, rate, rate*2, 2, 16, b'data', len(pcm))
    with open(filename,'wb') as f:
        f.write(header+pcm)
def create_wav(filename, freqs, duration_per_note=0.3, volume=0.3, wave_type='sine'):
    sample_rate=22050
    data=[]
    for freq in freqs:
        if freq==0:
            n=int(sample_rate*duration_per_note)
            data.extend([0]*n)
        else:
            n=int(sample_rate*duration_per_note)
            for i in range(n):
                t=i/sample_rate
                if wave_type=='saw':
                    val=2*(freq*t%1)-1
                else:
                    val=math.sin(2*math.pi*freq*t)
                if wave_type=='distorted':
                    val=math.sin(2*math.pi*freq*t)+0.3*math.sin(4*math.pi*freq*t)
                data.append(int(volume*32767*val))
    save_wav(filename, data, sample_rate)
def create_gameover_wav(filename):
    sample_rate=22050
    data=[]
    volume=0.6
    horror_freqs=[480,360,240,180,120,80,45]
    for freq in horror_freqs:
        n=int(sample_rate*0.35)
        for i in range(n):
            vibrato=1+0.05*math.sin(2*math.pi*8*i/sample_rate)
            val=math.sin(2*math.pi*freq*vibrato*i/sample_rate)
            val+=0.3*math.sin(2*math.pi*freq*1.5*i/sample_rate)
            envelope=1.0-(i/n)*0.3
            data.append(int(volume*32767*val*envelope))
        data.extend([0]*int(sample_rate*0.08))
    for freq in [55,30]:
        n=int(sample_rate*0.6)
        for i in range(n):
            val=math.sin(2*math.pi*freq*i/sample_rate)
            envelope=math.exp(-3*i/n)
            data.append(int(volume*32767*val*envelope))
    save_wav(filename, data, sample_rate)
tmpdir=tempfile.gettempdir()
bgm_file=os.path.join(tmpdir,"bgm.wav")
create_wav(bgm_file, [130,0,130,155,130,0,130,155, 98,0,110,130, 130,0,130,155]*2, 0.25, 0.15)
move_file=os.path.join(tmpdir,"move.wav")
create_wav(move_file, [600,800], 0.05, 0.4)
dead_file=os.path.join(tmpdir,"dead.wav")
create_wav(dead_file, [400,200,100,50], 0.2, 0.5)
win_file=os.path.join(tmpdir,"win.wav")
create_wav(win_file, [400,500,600,800,1000], 0.12, 0.5)
dash_file=os.path.join(tmpdir,"dash.wav")
create_wav(dash_file, [200,400,800,1200], 0.08, 0.6)
hit_file=os.path.join(tmpdir,"hit.wav")
create_wav(hit_file, [150,50,200,100], 0.06, 0.7)
see_file=os.path.join(tmpdir,"see.wav")
create_wav(see_file, [300,600,900], 0.1, 0.5)
gameover_file=os.path.join(tmpdir,"gameover.wav")
create_gameover_wav(gameover_file)
try:
    pygame.mixer.music.load(bgm_file)
    pygame.mixer.music.set_volume(0.35)
    pygame.mixer.music.play(-1)
except: pass
try:
    snd_move=pygame.mixer.Sound(move_file)
    snd_dead=pygame.mixer.Sound(dead_file)
    snd_win=pygame.mixer.Sound(win_file)
    snd_dash=pygame.mixer.Sound(dash_file)
    snd_hit=pygame.mixer.Sound(hit_file)
    snd_see=pygame.mixer.Sound(see_file)
    snd_gameover=pygame.mixer.Sound(gameover_file)
    has_sfx=True
except: has_sfx=False
if WEB:
    W, H = 720, 1280  # fixed portrait size in the browser
    screen = pygame.display.set_mode((W, H))
else:
    W,H = pygame.display.Info().current_w, pygame.display.Info().current_h
    if W == 0 or H == 0:
        W, H = 1080, 1920
    screen = pygame.display.set_mode((W, H), pygame.FULLSCREEN)
pygame.display.set_caption("MAZE ESCAPE")
level=1; MAX_LEVEL=12
lives=3; MAX_LIVES=3
sound_on=True; music_on=True
dust_particles=[]
_dust_cache={}
class Dust:
    def __init__(self, x, y, color=(180,160,120), big=False):
        self.x=x + random.randint(-10,10)
        self.y=y + random.randint(-10,10)
        self.vx=random.uniform(-2.5,2.5) if not big else random.uniform(-5,5)
        self.vy=random.uniform(-2.5,2.5) if not big else random.uniform(-5,5)
        self.life=20 if not big else 35
        self.max_life=self.life
        self.size=random.randint(2,7) if not big else random.randint(6,12)
        self.color=color
    def update(self):
        self.x+=self.vx; self.y+=self.vy
        self.vx*=0.92; self.vy*=0.92
        self.life-=1
    def draw(self):
        alpha=int(255*self.life/self.max_life)
        if alpha<=0: return
        bucket=min(7, alpha//32)
        key=(self.size, tuple(self.color[:3]), bucket)
        s=_dust_cache.get(key)
        if s is None:
            s=pygame.Surface((self.size*2,self.size*2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.color[:3], bucket*32+31), (self.size,self.size), self.size)
            _dust_cache[key]=s
        screen.blit(s, (int(self.x-self.size), int(self.y-self.size)))
def add_dust_burst(x,y, amount=8, color=(180,160,120), big=False):
    if len(dust_particles)>250: return  # SMOOTH: limit the number of particles
    for _ in range(amount):
        dust_particles.append(Dust(x,y,color,big))
def get_level_cfg(lv):
    return {"rows": min(7+lv, 12), "cols": min(7+lv, 12), "zombies": min(1+lv, 8), "slow_speed": 55, "fast_speed": 18}
def calc_cell(rows, cols):
    available_w = W - 100
    available_h = H - 400
    SIZE = min(available_w, available_h)
    return max(20, SIZE // max(rows, cols))
ROWS,COLS=9,9
CELL=calc_cell(ROWS,COLS)
OX=(W - COLS * CELL)//2
OY=80 + (H - 400 - ROWS * CELL)//2
walls=[]
maze_surf=None
MAZE_PAD=4
def build_maze_surface():
    # SMOOTH: draw the maze only once, then just blit it every frame
    global maze_surf
    P=MAZE_PAD
    ms=pygame.Surface((COLS*CELL+2*P, ROWS*CELL+2*P))
    ms.fill((12,12,18))
    for r in range(ROWS):
        for c in range(COLS):
            x=P+c*CELL; y=P+r*CELL
            pygame.draw.rect(ms, (35,35,45), (x,y,CELL,CELL))
            pygame.draw.rect(ms, (30,30,38), (x,y,CELL,CELL), 1)
            if 'N' in walls[r][c]: pygame.draw.line(ms, (110,110,120), (x,y), (x+CELL,y), 4)
            if 'S' in walls[r][c]: pygame.draw.line(ms, (110,110,120), (x,y+CELL), (x+CELL,y+CELL), 4)
            if 'W' in walls[r][c]: pygame.draw.line(ms, (110,110,120), (x,y), (x,y+CELL), 4)
            if 'E' in walls[r][c]: pygame.draw.line(ms, (110,110,120), (x+CELL,y), (x+CELL,y+CELL), 4)
    pygame.draw.rect(ms, (150,150,170), (P, P, COLS*CELL, ROWS*CELL), 3)
    maze_surf=ms
def gen_maze():
    global walls, ROWS, COLS, CELL, OX, OY
    cfg=get_level_cfg(level)
    ROWS=cfg["rows"]; COLS=cfg["cols"]
    CELL=calc_cell(ROWS,COLS)
    OX=(W - COLS*CELL)//2
    available_h = H - 400
    OY=70 + (available_h - ROWS*CELL)//2
    walls=[[set(['N','S','E','W']) for _ in range(COLS)] for _ in range(ROWS)]
    vis=[[False]*COLS for _ in range(ROWS)]
    stack=[(0,0)]; vis[0][0]=True
    while stack:
        r,c=stack[-1]
        nb=[]
        if r>0 and not vis[r-1][c]: nb.append((r-1,c,'N','S'))
        if r<ROWS-1 and not vis[r+1][c]: nb.append((r+1,c,'S','N'))
        if c>0 and not vis[r][c-1]: nb.append((r,c-1,'W','E'))
        if c<COLS-1 and not vis[r][c+1]: nb.append((r,c+1,'E','W'))
        if nb:
            nr,nc,d,opp=random.choice(nb)
            walls[r][c].discard(d); walls[nr][nc].discard(opp)
            vis[nr][nc]=True; stack.append((nr,nc))
        else: stack.pop()
    build_maze_surface()
player=[0,0]; goal=[0,0]; zombies=[]
pvis=[0.0,0.0]  # SMOOTH: drawn position (gradually follows the real position)
win=False; dead=False; all_clear=False; game_over=False
class Zombie:
    def __init__(self, r, c):
        self.r=r; self.c=c
        self.vr=float(r); self.vc=float(c)
        self.alert=False
        self.alert_timer=0
        self.move_cooldown=0
    def can_see_player(self):
        if self.r==player[0]:
            step=1 if player[1]>self.c else -1
            for cc in range(self.c+step, player[1], step):
                if 'E' in walls[self.r][cc-step] or 'W' in walls[self.r][cc]:
                    return False
            return True
        if self.c==player[1]:
            step=1 if player[0]>self.r else -1
            for rr in range(self.r+step, player[0], step):
                if 'S' in walls[rr-step][self.c] or 'N' in walls[rr][self.c]:
                    return False
            return True
        if abs(self.r-player[0])<=1 and abs(self.c-player[1])<=1:
            return True
        return False
def trigger_game_over():
    global game_over
    game_over=True
    try: pygame.mixer.music.stop()
    except: pass
    if sound_on and has_sfx:
        try:
            snd_dead.play()
            pygame.time.set_timer(pygame.USEREVENT, 320, 1)
        except: pass
def setup_level(full_reset=False):
    global zombies, win, dead, all_clear, game_over, lives, player, goal
    if full_reset:
        lives=MAX_LIVES
        try:
            if music_on:
                pygame.mixer.music.load(bgm_file)
                pygame.mixer.music.play(-1)
        except: pass
    gen_maze()
    player=[0,0]; goal=[ROWS-1, COLS-1]
    pvis[0]=0.0; pvis[1]=0.0
    zombies=[]
    cfg=get_level_cfg(level)
    for _ in range(cfg["zombies"]):
        while True:
            r=random.randint(ROWS//2, ROWS-1)
            c=random.randint(0, COLS-1)
            if [r,c]!=player and [r,c]!=goal:
                zombies.append(Zombie(r,c))
                break
    win=False; dead=False; all_clear=False; game_over=False
setup_level(full_reset=True)
dash_cooldown=0; dash_cooldown_max=60
dash_invincible=0
hit_cooldown=0; hit_cooldown_max=25
is_hitting=False; hit_timer=0
def do_dash(dr,dc):
    global dash_cooldown, dash_invincible, lives, game_over, win, dead
    if dash_cooldown>0 or win or dead or game_over or all_clear: return
    if dr==0 and dc==0: return
    dash_cooldown=dash_cooldown_max; dash_invincible=20
    px=OX+player[1]*CELL+CELL//2; py=OY+player[0]*CELL+CELL//2
    add_dust_burst(px, py, 15, (100,200,255), big=True)
    if sound_on and has_sfx: snd_dash.play()
    for _ in range(2):
        r,c=player
        if dr==-1 and 'N' in walls[r][c]: break
        if dr==1 and 'S' in walls[r][c]: break
        if dc==-1 and 'W' in walls[r][c]: break
        if dc==1 and 'E' in walls[r][c]: break
        player[0]+=dr; player[1]+=dc
        for z in zombies[:]:
            if z.r==player[0] and z.c==player[1]:
                zombies.remove(z)
                add_dust_burst(OX+z.c*CELL+CELL//2, OY+z.r*CELL+CELL//2, 25, (50,255,50), big=True)
        if player==goal:
            win=True
            if sound_on and has_sfx: snd_win.play()
            add_dust_burst(OX+goal[1]*CELL+CELL//2, OY+goal[0]*CELL+CELL//2, 25, (0,255,0), big=True)
            break
    px=OX+player[1]*CELL+CELL//2; py=OY+player[0]*CELL+CELL//2
    add_dust_burst(px, py, 15, (100,200,255), big=True)
def do_hit():
    global hit_cooldown, is_hitting, hit_timer
    if hit_cooldown>0 or win or dead or game_over or all_clear: return
    hit_cooldown=hit_cooldown_max
    is_hitting=True; hit_timer=15
    if sound_on and has_sfx: snd_hit.play()
    pr,pc=player
    px=OX+pc*CELL+CELL//2; py=OY+pr*CELL+CELL//2
    add_dust_burst(px, py, 10, (255,200,0), big=False)
    hit_range=[]
    for dr in [-1,0,1]:
        for dc in [-1,0,1]:
            hit_range.append((pr+dr, pc+dc))
    if last_joy_dir!=(0,0):
        dr,dc=last_joy_dir
        hit_range.append((pr+dr*2, pc+dc*2))
        hit_range.append((pr+dr, pc+dc))
    for z in zombies[:]:
        if (z.r,z.c) in hit_range:
            zombies.remove(z)
            add_dust_burst(OX+z.c*CELL+CELL//2, OY+z.r*CELL+CELL//2, 25, (255,50,50), big=True)
            add_dust_burst(OX+z.c*CELL+CELL//2, OY+z.r*CELL+CELL//2, 15, (255,255,0), big=True)
    add_dust_burst(px, py, 10, (255,150,0), big=True)
def try_move(dr,dc):
    global win, dead, lives, game_over, dash_invincible
    if win or dead or all_clear or game_over: return
    if dash_invincible>0 or is_hitting: return
    r,c=player
    if dr==-1 and 'N' in walls[r][c]: return
    if dr==1 and 'S' in walls[r][c]: return
    if dc==-1 and 'W' in walls[r][c]: return
    if dc==1 and 'E' in walls[r][c]: return
    old_px=OX+player[1]*CELL+CELL//2; old_py=OY+player[0]*CELL+CELL//2
    add_dust_burst(old_px, old_py, 5)
    player[0]+=dr; player[1]+=dc
    if sound_on and has_sfx: snd_move.play()
    for z in zombies:
        if z.r==player[0] and z.c==player[1] and dash_invincible<=0:
            lives-=1
            if lives<=0: trigger_game_over()
            else:
                if sound_on and has_sfx: snd_dead.play()
                add_dust_burst(old_px, old_py, 20, (255,100,100), big=True)
                dead=True
    if player==goal:
        win=True
        add_dust_burst(OX+goal[1]*CELL+CELL//2, OY+goal[0]*CELL+CELL//2, 25, (0,255,0), big=True)
        if sound_on and has_sfx: snd_win.play()
def move_zombies():
    global dead, lives, game_over
    cfg=get_level_cfg(level)
    for z in zombies:
        sees=z.can_see_player()
        if sees and not z.alert:
            z.alert=True; z.alert_timer=90
            if sound_on and has_sfx: snd_see.play()
            add_dust_burst(OX+z.c*CELL+CELL//2, OY+z.r*CELL+CELL//2, 8, (255,0,0), big=False)
        if z.alert:
            z.alert_timer-=1
            if z.alert_timer<=0: z.alert=False
        if z.alert: speed=cfg["fast_speed"]
        else:
            speed=cfg["slow_speed"]
            if random.random()<0.75: continue
        z.move_cooldown+=1
        if z.move_cooldown<speed: continue
        z.move_cooldown=0
        opts=[]
        if 'N' not in walls[z.r][z.c] and z.r>0: opts.append((-1,0))
        if 'S' not in walls[z.r][z.c] and z.r<ROWS-1: opts.append((1,0))
        if 'W' not in walls[z.r][z.c] and z.c>0: opts.append((0,-1))
        if 'E' not in walls[z.r][z.c] and z.c<COLS-1: opts.append((0,1))
        if not opts: continue
        if z.alert:
            best=None; bd=999
            for dr,dc in opts:
                d=abs((z.r+dr)-player[0])+abs((z.c+dc)-player[1])
                if d<bd: bd=d; best=(dr,dc)
            if best:
                z.r+=best[0]; z.c+=best[1]
                add_dust_burst(OX+z.c*CELL+CELL//2, OY+z.r*CELL+CELL//2, 2, (255,150,150), big=False)
        else:
            if random.random()<0.5:
                dr,dc=random.choice(opts); z.r+=dr; z.c+=dc
        if z.r==player[0] and z.c==player[1] and dash_invincible<=0 and not is_hitting:
            lives-=1
            if lives<=0: trigger_game_over()
            else:
                if sound_on and has_sfx: snd_dead.play()
                px=OX+player[1]*CELL+CELL//2; py=OY+player[0]*CELL+CELL//2
                add_dust_burst(px, py, 20, (255,100,100), big=True)
                dead=True
joy_x=W//2 - 130; joy_y=H-160; joy_r=65
joy_active=False; joy_dx=0; joy_dy=0
stick_x=joy_x; stick_y=joy_y
dash_x=W//2 + 20; dash_y=H-160; dash_r=32
hit_x=W//2 + 110; hit_y=H-160; hit_r=35
SETTINGS_BTN=pygame.Rect(W-170, 10, 150, 70)
in_settings=False; drag_mode=False; drag_target=None
clock=pygame.time.Clock()
running=True
cooldown=0; z_timer=0; dead_timer=0
last_joy_dir=(0,0)
def smooth(v,t,k=0.3):
    d=t-v
    if abs(d)>2.6 or abs(d)<0.01: return float(t)
    return v+d*k
async def main():
    global all_clear, c, cfg, cooldown, d, dash_cooldown, dash_invincible, dash_r, dash_x, dash_y, dc, dead, dead_timer, dr, drag_mode, drag_target, hit_cooldown, hit_r, hit_timer, hit_x, hit_y, i, in_settings, is_hitting, joy_active, joy_dx, joy_dy, joy_r, joy_x, joy_y, last_joy_dir, level, lives, music_on, player, px, py, r, running, sound_on, stick_x, stick_y, t, y, z, z_timer
    while running:
        clock.tick(60)
        cooldown+=1; z_timer+=1
        if dash_cooldown>0: dash_cooldown-=1
        if dash_invincible>0: dash_invincible-=1
        if hit_cooldown>0: hit_cooldown-=1
        if hit_timer>0: hit_timer-=1
        else: is_hitting=False
        if not win and not dead and not in_settings and not all_clear and not game_over:
            move_zombies()
        if joy_active and cooldown>14 and not win and not dead and not in_settings and not drag_mode and not all_clear and not game_over and dash_invincible<=0 and not is_hitting:
            cooldown=0
            if abs(joy_dx)>abs(joy_dy):
                if joy_dx>0.4: try_move(0,1); last_joy_dir=(0,1)
                elif joy_dx<-0.4: try_move(0,-1); last_joy_dir=(0,-1)
            else:
                if joy_dy>0.4: try_move(1,0); last_joy_dir=(1,0)
                elif joy_dy<-0.4: try_move(-1,0); last_joy_dir=(-1,0)
        if dead and not game_over:
            dead_timer+=1
            if dead_timer>70:
                player=[0,0]; dead=False; dead_timer=0
                add_dust_burst(OX+player[1]*CELL+CELL//2, OY+player[0]*CELL+CELL//2, 12)
        screen.fill((12,12,18))
        f_small=F(22)
        f_small2=F(16)
        cfg=get_level_cfg(level)
        txt=f_small.render(f"MAZE ESCAPE - LVL {level}/{MAX_LEVEL} Z:{len(zombies)}", True, (255,255,255))
        screen.blit(txt, (15,6))
        hx=15; hy=30
        for i in range(MAX_LIVES):
            color=(255,50,50) if i<lives else (80,80,80)
            pygame.draw.circle(screen, color, (hx+7, hy+7), 8)
            pygame.draw.circle(screen, color, (hx+16, hy+7), 8)
            pygame.draw.polygon(screen, color, [(hx, hy+8), (hx+23, hy+8), (hx+11, hy+20)])
            hx+=30
        screen.blit(f_small2.render(f"MAZE ESCAPE | EASY MODE + GAME OVER SOUND!", True, (100,255,100)), (110, 32))
        screen.blit(maze_surf,(OX-MAZE_PAD,OY-MAZE_PAD))
        gx=OX+goal[1]*CELL; gy=OY+goal[0]*CELL
        pygame.draw.rect(screen, (0,220,0), (gx+4,gy+4,CELL-8,CELL-8))
        screen.blit(f_small2.render("EXIT", True, (0,0,0)), (gx+3, gy+CELL//2-5))
        for z in zombies:
            z.vr=smooth(z.vr,z.r); z.vc=smooth(z.vc,z.c)
            zx=int(OX+z.vc*CELL+CELL//2); zy=int(OY+z.vr*CELL+CELL//2)
            if z.alert:
                pygame.draw.circle(screen, (255,80,80), (zx,zy), CELL//3+1)
                pygame.draw.circle(screen, (255,60,60), (zx,zy), CELL//3)
                eye_d = max(3, CELL//10)
                pygame.draw.circle(screen, (255,220,0), (zx-eye_d,zy-4), 4)
                pygame.draw.circle(screen, (255,220,0), (zx+eye_d,zy-4), 4)
                if z.alert_timer>70:
                    screen.blit(f_small2.render("!", True, (255,255,0)), (zx+10, zy-15))
            else:
                pygame.draw.circle(screen, (60,130,60), (zx,zy), CELL//3)
                eye_d2 = max(2, CELL//12)
                pygame.draw.circle(screen, (120,160,120), (zx-eye_d2,zy-2), 2)
                pygame.draw.circle(screen, (120,160,120), (zx+eye_d2,zy-2), 2)
        pvis[0]=smooth(pvis[0],player[0]); pvis[1]=smooth(pvis[1],player[1])
        if not game_over and not dead:
            px=int(OX+pvis[1]*CELL+CELL//2); py=int(OY+pvis[0]*CELL+CELL//2)
            if dash_invincible>0 and dash_invincible%4<2:
                pygame.draw.circle(screen, (100,200,255), (px,py), CELL//3+6)
            if is_hitting:
                pygame.draw.circle(screen, (255,200,0), (px,py), CELL//3+12, 4)
                dr,dc=last_joy_dir
                if dr!=0 or dc!=0:
                    fx=px+dc*CELL//2; fy=py+dr*CELL//2
                    pygame.draw.circle(screen, (255,255,0), (fx,fy), 8)
            pygame.draw.circle(screen, (80,150,255), (px,py), CELL//3)
            pygame.draw.circle(screen, (255,255,255), (px,py), CELL//3, 2)
            eye_dist = max(3, CELL//8)
            eye_y_offset = -CELL//12
            eye_size = max(2, CELL//18)
            pygame.draw.circle(screen, (255,255,255), (px - eye_dist, py + eye_y_offset), eye_size)
            pygame.draw.circle(screen, (0,0,0), (px - eye_dist, py + eye_y_offset), eye_size//2)
            pygame.draw.circle(screen, (255,255,255), (px + eye_dist, py + eye_y_offset), eye_size)
            pygame.draw.circle(screen, (0,0,0), (px + eye_dist, py + eye_y_offset), eye_size//2)
        for d in dust_particles[:]:
            d.update(); d.draw()
            if d.life<=0: dust_particles.remove(d)
        pygame.draw.rect(screen, (60,60,70), SETTINGS_BTN, border_radius=14)
        _t_set=F(44).render("SET", True, (255,255,255)); screen.blit(_t_set, _t_set.get_rect(center=SETTINGS_BTN.center))
        stick_size=int(joy_r*0.4)
        _show_controls = True  # FIX: controls are always visible below the box so they can be dragged
        if _show_controls and drag_mode and drag_target=="joystick":
            pygame.draw.circle(screen, (0,200,0), (joy_x, joy_y), joy_r)
            pygame.draw.circle(screen, (255,255,0), (joy_x, joy_y), joy_r, 4)
            pygame.draw.circle(screen, (255,255,0), (joy_x, joy_y), stick_size)
        elif _show_controls:
            pygame.draw.circle(screen, (45,45,65), (joy_x, joy_y), joy_r)
            pygame.draw.circle(screen, (90,90,120), (joy_x, joy_y), joy_r, 3)
            pygame.draw.circle(screen, (130,130,200) if joy_active else (70,70,100), (int(stick_x), int(stick_y)), stick_size)
        if _show_controls and drag_mode and drag_target=="dash":
            pygame.draw.circle(screen, (0,200,0), (dash_x, dash_y), dash_r+5)
            pygame.draw.circle(screen, (255,255,0), (dash_x, dash_y), dash_r+5, 4)
            pygame.draw.circle(screen, (255,255,0), (dash_x, dash_y), dash_r)
        elif _show_controls:
            dash_ready=dash_cooldown==0
            dash_color=(0,180,255) if dash_ready else (80,80,80)
            border_color=(100,220,255) if dash_ready else (50,50,50)
            pygame.draw.circle(screen, dash_color, (dash_x, dash_y), dash_r)
            pygame.draw.circle(screen, border_color, (dash_x, dash_y), dash_r, 3)
            txt_dash=F(max(12,int(dash_r*0.45))).render("DASH", True, (255,255,255))
            screen.blit(txt_dash, txt_dash.get_rect(center=(dash_x, dash_y)))
        if _show_controls and drag_mode and drag_target=="hit":
            pygame.draw.circle(screen, (0,200,0), (hit_x, hit_y), hit_r+5)
            pygame.draw.circle(screen, (255,255,0), (hit_x, hit_y), hit_r+5, 4)
            pygame.draw.circle(screen, (255,150,0), (hit_x, hit_y), hit_r)
            txt_hit=F(max(12,int(hit_r*0.5))).render("HIT", True, (0,0,0))
            screen.blit(txt_hit, txt_hit.get_rect(center=(hit_x, hit_y)))
        elif _show_controls:
            hit_ready=hit_cooldown==0
            hit_color=(255,140,0) if hit_ready else (80,80,80)
            hit_border=(255,200,0) if hit_ready else (50,50,50)
            pygame.draw.circle(screen, hit_color, (hit_x, hit_y), hit_r)
            pygame.draw.circle(screen, hit_border, (hit_x, hit_y), hit_r, 3)
            txt_hit=F(max(12,int(hit_r*0.5))).render("HIT", True, (255,255,255))
            screen.blit(txt_hit, txt_hit.get_rect(center=(hit_x, hit_y-4)))
        if win and not all_clear and not game_over:
            screen.blit(overlay((0,0,0),180),(0,0))
            if level<MAX_LEVEL:
                t=F(55).render(f'LEVEL {level} CLEAR!', True, (0,255,0))
                screen.blit(t, t.get_rect(center=(W//2,H//2-20)))
                screen.blit(f_small.render('TAP FOR NEXT LEVEL', True, (255,255,255)), f_small.render('TAP FOR NEXT LEVEL', True, (255,255,255)).get_rect(center=(W//2,H//2+30)))
            else: all_clear=True
        if all_clear:
            screen.blit(overlay((0,50,0),200),(0,0))
            t=F(45).render('COMPLETE!', True, (255,255,0))
            screen.blit(t, t.get_rect(center=(W//2,H//2-40)))
            screen.blit(f_small.render(f'Finished 1-12 with {lives} lives!', True, (255,255,255)), f_small.render(f'Finished 1-12 with {lives} lives!', True, (255,255,255)).get_rect(center=(W//2,H//2+10)))
            screen.blit(f_small.render('TAP TO RESTART', True, (200,200,200)), f_small.render('TAP TO RESTART', True, (200,200,200)).get_rect(center=(W//2,H//2+40)))
        if dead and not game_over:
            screen.blit(overlay((80,0,0),150),(0,0))
            t=F(50).render(f'HIT! Lives: {lives}', True, (255,200,0))
            screen.blit(t, t.get_rect(center=(W//2,H//2-10)))
            screen.blit(f_small.render('Respawning...', True, (255,255,255)), f_small.render('Respawning...', True, (255,255,255)).get_rect(center=(W//2,H//2+30)))
        if game_over:
            screen.blit(overlay((40,0,0),210),(0,0))
            t=F(60).render('GAME OVER!', True, (255,0,0))
            screen.blit(t, t.get_rect(center=(W//2,H//2-50)))
            screen.blit(f_small.render(f'Died on LEVEL {level}', True, (255,150,150)), f_small.render(f'Died on LEVEL {level}', True, (255,150,150)).get_rect(center=(W//2,H//2+0)))
            screen.blit(f_small.render('TAP TO RESTART FROM LEVEL 1', True, (200,200,200)), f_small.render('TAP TO RESTART FROM LEVEL 1', True, (200,200,200)).get_rect(center=(W//2,H//2+40)))
        if in_settings:
            # BIG SETTINGS: everything is scaled (S) to the screen size so it is clear and easy to read.
            # The controls at the bottom are not covered, so they can still be dragged.
            S=max(1.0, min((W-20)/490.0, (H-340)/960.0))
            def s(n): return int(n*S)
            pw = W - 20
            if drag_mode:
                # DRAG MODE: only a small bar at the top so the whole screen and the joystick/dash/hit are visible
                z0=pygame.Rect(0,0,0,0)
                level_btns=[]
                btn_adjust_joy=btn_joy_minus=btn_joy_plus=btn_joy_reset=z0
                btn_adjust_dash=btn_dash_minus=btn_dash_plus=btn_dash_reset=z0
                btn_adjust_hit=btn_hit_minus=btn_hit_plus=btn_hit_reset=z0
                btn_save=btn_music=btn_sound=btn_lives=btn_reset_pos=btn_close=btn_exit=z0
                bar=pygame.Rect(10, 10, pw, s(110))
                pygame.draw.rect(screen, (42,42,60), bar, border_radius=s(18))
                pygame.draw.rect(screen, (255,255,100), bar, 3, border_radius=s(18))
                msg=F(s(34)).render(f"TAP where to place the {drag_target.upper()}", True, (255,255,255))
                screen.blit(msg, (bar.x+s(20), bar.y+s(15)))
                btn_done=pygame.Rect(bar.x+s(20), bar.y+s(55), bar.w-s(40), s(44))
                pygame.draw.rect(screen, (0,170,80), btn_done, border_radius=s(12))
                t_done=F(s(34)).render("DONE (back to settings)", True, (255,255,255))
                screen.blit(t_done, t_done.get_rect(center=btn_done.center))
            else:
                btn_done=pygame.Rect(0,0,0,0)
                ph = s(950)
                bx = 10
                by = 10
                pygame.draw.rect(screen, (0,0,0), (bx+s(6), by+s(6), pw, ph), border_radius=s(20))
                pygame.draw.rect(screen, (42,42,60), (bx, by, pw, ph), border_radius=s(18))
                pygame.draw.rect(screen, (160,160,190), (bx, by, pw, ph), 3, border_radius=s(20))
                font_title = F(s(60))
                font_sub = F(s(34))
                font_label = F(s(36))
                font_btn = F(s(34))
                font_small = F(s(30))
                ix = bx + s(20)
                iw = pw - s(40)
                gap = s(10)
                title = font_title.render("MAZE ESCAPE", True, (255,235,59))
                screen.blit(title, (ix, by+s(15)))
                sub = font_sub.render(f"Level {level} | Lives {lives}", True, (120,255,120))
                screen.blit(sub, (ix, by+s(55)))
                pygame.draw.line(screen, (80,80,100), (ix, by+s(85)), (ix+iw, by+s(85)), 2)
                y = by+s(95)
                screen.blit(font_label.render("SELECT LEVEL:", True, (200,220,255)), (ix, y))
                y+=s(30)
                level_btns=[]
                lvl_w = (iw - 3*gap)//4
                for i in range(12):
                    r=i//4; c=i%4
                    btn=pygame.Rect(ix + c*(lvl_w+gap), y + r*s(55), lvl_w, s(45))
                    is_sel = (i+1)==level
                    col = (0,170,80) if is_sel else (65,65,85)
                    border = (255,255,100) if is_sel else (110,110,130)
                    pygame.draw.rect(screen, col, btn, border_radius=s(12))
                    pygame.draw.rect(screen, border, btn, 3, border_radius=s(12))
                    txt = font_btn.render(f"{i+1}", True, (255,255,255))
                    screen.blit(txt, txt.get_rect(center=btn.center))
                    level_btns.append(btn)
                y+=s(170)
                pygame.draw.line(screen, (70,70,90), (ix, y), (ix+iw, y), 1)
                y+=s(12)
                def adjust_row(label, lcol, dcol, dtxt, y):
                    screen.blit(font_label.render(label, True, lcol), (ix, y))
                    y2=y+s(32)
                    w_drag=int(iw*0.40); w_pm=int(iw*0.13); w_rst=iw-w_drag-2*w_pm-3*gap
                    r_drag=pygame.Rect(ix, y2, w_drag, s(44))
                    r_minus=pygame.Rect(r_drag.right+gap, y2, w_pm, s(44))
                    r_plus=pygame.Rect(r_minus.right+gap, y2, w_pm, s(44))
                    r_reset=pygame.Rect(r_plus.right+gap, y2, w_rst, s(44))
                    for rect,col,txt,fnt in ((r_drag,dcol,dtxt,font_small),(r_minus,(110,80,20),"-",font_btn),(r_plus,(20,110,80),"+",font_btn),(r_reset,(75,75,90),"RESET",font_small)):
                        pygame.draw.rect(screen, col, rect, border_radius=s(10))
                        t=fnt.render(txt, True, (255,255,255))
                        screen.blit(t, t.get_rect(center=rect.center))
                    return r_drag, r_minus, r_plus, r_reset
                btn_adjust_joy, btn_joy_minus, btn_joy_plus, btn_joy_reset = adjust_row(f"JOYSTICK Size:{joy_r}", (150,255,150), (0,130,90), "DRAG JOY", y)
                y+=s(90)
                btn_adjust_dash, btn_dash_minus, btn_dash_plus, btn_dash_reset = adjust_row(f"DASH Size:{dash_r}", (100,200,255), (0,100,160), "DRAG DASH", y)
                y+=s(90)
                btn_adjust_hit, btn_hit_minus, btn_hit_plus, btn_hit_reset = adjust_row(f"HIT Size:{hit_r}", (255,200,100), (160,100,20), "DRAG HIT", y)
                y+=s(94)
                pygame.draw.line(screen, (70,70,90), (ix, y), (ix+iw, y), 1)
                y+=s(14)
                btn_save=pygame.Rect(ix, y, iw, s(48))
                pygame.draw.rect(screen, (50,120,220), btn_save, border_radius=s(12))
                t_save=font_btn.render("SAVE & CLOSE SETTINGS", True, (255,255,255))
                screen.blit(t_save, t_save.get_rect(center=btn_save.center))
                y+=s(58)
                half_w=(iw-gap)//2
                btn_music=pygame.Rect(ix, y, half_w, s(44))
                pygame.draw.rect(screen, (0,150,0) if music_on else (90,90,90), btn_music, border_radius=s(10))
                t_m=font_small.render(f"MUSIC: {'ON' if music_on else 'OFF'}", True, (255,255,255))
                screen.blit(t_m, t_m.get_rect(center=btn_music.center))
                btn_sound=pygame.Rect(ix+half_w+gap, y, half_w, s(44))
                pygame.draw.rect(screen, (0,150,0) if sound_on else (90,90,90), btn_sound, border_radius=s(10))
                t_s=font_small.render(f"SOUND: {'ON' if sound_on else 'OFF'}", True, (255,255,255))
                screen.blit(t_s, t_s.get_rect(center=btn_sound.center))
                y+=s(54)
                btn_lives=pygame.Rect(ix, y, iw, s(44))
                pygame.draw.rect(screen, (170,50,50), btn_lives, border_radius=s(10))
                t_l=font_small.render(f"RESET LIVES ({lives} -> 3)", True, (255,255,255))
                screen.blit(t_l, t_l.get_rect(center=btn_lives.center))
                y+=s(54)
                btn_reset_pos=pygame.Rect(ix, y, iw, s(44))
                pygame.draw.rect(screen, (0,130,130), btn_reset_pos, border_radius=s(10))
                t_rp=font_small.render("RESET POSITIONS (Joystick / Dash / Hit)", True, (255,255,255))
                screen.blit(t_rp, t_rp.get_rect(center=btn_reset_pos.center))
                y+=s(54)
                btn_close=pygame.Rect(ix, y, iw, s(44))
                pygame.draw.rect(screen, (70,70,85), btn_close, border_radius=s(10))
                t_c=font_small.render("CLOSE SETTINGS", True, (255,255,255))
                screen.blit(t_c, t_c.get_rect(center=btn_close.center))
                y+=s(54)
                btn_exit=pygame.Rect(ix, y, iw, s(52))
                pygame.draw.rect(screen, (190,30,30), btn_exit, border_radius=s(12))
                pygame.draw.rect(screen, (255,100,100), btn_exit, 2, border_radius=s(12))
                t5=font_btn.render("EXIT GAME", True, (255,255,255))
                screen.blit(t5, t5.get_rect(center=btn_exit.center))
            pygame.display.flip()
            for event in pygame.event.get():
                if event.type==pygame.QUIT: running=False
                if event.type==pygame.USEREVENT:
                    if sound_on and has_sfx:
                        try: snd_gameover.play()
                        except: pass
                if event.type==pygame.MOUSEBUTTONDOWN:
                    mx,my=event.pos
                    for i,btn in enumerate(level_btns):
                        if btn.collidepoint(mx,my): level=i+1; setup_level()
                    if btn_adjust_joy.collidepoint(mx,my): drag_mode=True; drag_target="joystick"
                    elif btn_adjust_dash.collidepoint(mx,my): drag_mode=True; drag_target="dash"
                    elif btn_adjust_hit.collidepoint(mx,my): drag_mode=True; drag_target="hit"
                    elif btn_joy_minus.collidepoint(mx,my): joy_r=max(30, joy_r-5); stick_x=joy_x; stick_y=joy_y
                    elif btn_joy_plus.collidepoint(mx,my): joy_r=min(150, joy_r+5); stick_x=joy_x; stick_y=joy_y
                    elif btn_joy_reset.collidepoint(mx,my): joy_r=65; joy_x=W//2-130; joy_y=H-160; stick_x=joy_x; stick_y=joy_y
                    elif btn_dash_minus.collidepoint(mx,my): dash_r=max(20, dash_r-3)
                    elif btn_dash_plus.collidepoint(mx,my): dash_r=min(80, dash_r+3)
                    elif btn_dash_reset.collidepoint(mx,my): dash_r=32; dash_x=W//2+20; dash_y=H-160
                    elif btn_hit_minus.collidepoint(mx,my): hit_r=max(20, hit_r-3)
                    elif btn_hit_plus.collidepoint(mx,my): hit_r=min(80, hit_r+3)
                    elif btn_hit_reset.collidepoint(mx,my): hit_r=35; hit_x=W//2+110; hit_y=H-160
                    elif btn_save.collidepoint(mx,my): in_settings=False; drag_mode=False; drag_target=None; joy_active=False; stick_x=joy_x; stick_y=joy_y
                    elif btn_music.collidepoint(mx,my): music_on=not music_on; pygame.mixer.music.unpause() if music_on else pygame.mixer.music.pause()
                    elif btn_sound.collidepoint(mx,my): sound_on=not sound_on
                    elif btn_lives.collidepoint(mx,my): lives=MAX_LIVES
                    elif btn_reset_pos.collidepoint(mx,my): joy_x=W//2-130; joy_y=H-160; stick_x=joy_x; stick_y=joy_y; joy_r=65; dash_x=W//2+20; dash_y=H-160; dash_r=32; hit_x=W//2+110; hit_y=H-160; hit_r=35; drag_mode=False; drag_target=None
                    elif btn_done.collidepoint(mx,my): drag_mode=False; drag_target=None
                    elif btn_close.collidepoint(mx,my): in_settings=False; drag_mode=False; drag_target=None
                    elif btn_exit.collidepoint(mx,my):
                        if WEB: in_settings=False  # a web page cannot close itself
                        else: running=False
                    elif drag_mode:
                        # FIX: only the selected control moves, and you must tap near the circle (150px) first
                        # It no longer follows wherever you drag
                        if drag_target=="joystick" and math.hypot(mx-joy_x, my-joy_y)<150: joy_x=mx; joy_y=my; stick_x=mx; stick_y=my
                        elif drag_target=="dash" and math.hypot(mx-dash_x, my-dash_y)<150: dash_x=mx; dash_y=my
                        elif drag_target=="hit" and math.hypot(mx-hit_x, my-hit_y)<150: hit_x=mx; hit_y=my
                if event.type==pygame.MOUSEMOTION and drag_mode and pygame.mouse.get_pressed()[0]:
                    mx,my=event.pos
                    # FIX: you must actually hold the circle, not just anywhere
                    if drag_target=="joystick" and math.hypot(mx-joy_x, my-joy_y)<150: joy_x=mx; joy_y=my; stick_x=mx; stick_y=my
                    elif drag_target=="dash" and math.hypot(mx-dash_x, my-dash_y)<150: dash_x=mx; dash_y=my
                    elif drag_target=="hit" and math.hypot(mx-hit_x, my-hit_y)<150: hit_x=mx; hit_y=my
                if event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE: in_settings=False; drag_mode=False; drag_target=None
            await asyncio.sleep(0)
            continue
        pygame.display.flip()
        for event in pygame.event.get():
            if event.type==pygame.QUIT: running=False
            if event.type==pygame.USEREVENT:
                if sound_on and has_sfx:
                    try: snd_gameover.play()
                    except: pass
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_ESCAPE:
                    if in_settings: in_settings=False; drag_mode=False; drag_target=None
                    else: in_settings=True; drag_mode=False; drag_target=None
                if event.key==pygame.K_SPACE: do_dash(last_joy_dir[0], last_joy_dir[1])
                if event.key==pygame.K_f: do_hit()
            if event.type==pygame.MOUSEBUTTONDOWN:
                mx,my=event.pos
                if SETTINGS_BTN.collidepoint(mx,my): in_settings=True; drag_mode=False; drag_target=None
                elif math.hypot(mx-dash_x, my-dash_y)<dash_r+10:
                    do_dash(last_joy_dir[0], last_joy_dir[1])
                elif math.hypot(mx-hit_x, my-hit_y)<hit_r+10:
                    do_hit()
                elif all_clear or game_over: level=1; setup_level(full_reset=True)
                elif win:
                    if level<MAX_LEVEL: level+=1; setup_level()
                    else: all_clear=True
                else:
                    if math.hypot(mx-joy_x, my-joy_y)<joy_r+15: joy_active=True
            if event.type==pygame.MOUSEMOTION and joy_active and not drag_mode and not in_settings:
                mx,my=event.pos; dx=mx-joy_x; dy=my-joy_y
                dist=math.hypot(dx,dy)
                if dist>joy_r:
                    ang=math.atan2(dy,dx); dx=math.cos(ang)*joy_r; dy=math.sin(ang)*joy_r
                stick_x=joy_x+dx; stick_y=joy_y+dy; joy_dx=dx/joy_r; joy_dy=dy/joy_r
                if abs(joy_dx)>abs(joy_dy):
                    last_joy_dir=(0,1) if joy_dx>0 else (0,-1)
                else:
                    last_joy_dir=(1,0) if joy_dy>0 else (-1,0)
            if event.type==pygame.MOUSEBUTTONUP and not drag_mode:
                joy_active=False; stick_x=joy_x; stick_y=joy_y; joy_dx=0; joy_dy=0
        await asyncio.sleep(0)
    pygame.quit()

asyncio.run(main())
