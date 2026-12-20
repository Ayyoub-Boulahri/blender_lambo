import numpy as np, os, sys
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile
SR, DUR = 48000, 13.0
N = int(SR*DUR); t = np.arange(N)/SR; out = sys.argv[1]
def noise(n=N): return np.frombuffer(os.urandom(n*2), dtype=np.int16).astype(float)/32768
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], 'band', fs=SR, output='sos'), x)
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def curve(pts): return np.interp(t, [p[0] for p in pts], [p[1] for p in pts])
def norm(x): return x/(np.max(np.abs(x))+1e-9)
def slow(rate, lo, hi):      # smooth random movement
    k = int(DUR*rate)+3; v = (noise(k)+1)/2; return lo+(hi-lo)*np.interp(t*rate, np.arange(k), v)
CUTS = [0, 3, 6, 9.5, 13]
def seg(i, fade=.025): return np.clip((t-CUTS[i])/fade+.5, 0, 1)*np.clip((CUTS[i+1]-t)/fade+.5, 0, 1)
def st(x, pan): a = (pan+1)*np.pi/4; return np.stack([x*np.cos(a), x*np.sin(a)], 1)

# ---- Fly-by geometry for shot 1 (matches the animation: 20 m/s, camera at x=57, 4.1 m to the side)
x = 10+20*t-57; d1 = np.sqrt(x**2+4.1**2); te = t-d1/210          # time the sound left the car

# ---- Engine: revs climb, with two gear changes
rpm_p = [(-1,4300),(0,4700),(2.9,6900),(4.9,8000),(5.02,5700),(8.0,8100),(8.12,5900),(11.2,8300),(11.32,6300),(13,7600)]
def engine(tt):
    rpm = np.interp(tt, *zip(*rpm_p)); rpm = rpm*(1+.004*np.sin(2*np.pi*6.3*tt)+.003*np.sin(2*np.pi*11*tt))
    ph = 2*np.pi*np.cumsum(rpm/60*np.gradient(tt)); s = np.zeros(N)
    for o, a in {.5:.10, 1:.14, 1.5:.55, 2:.16, 3:.95, 4.5:.55, 6:1.0, 7.5:.36, 9:.34, 12:.22, 15:.12, 18:.14, 24:.08, 30:.05, 36:.03}.items():
        s += a*slow(17, .75, 1.15)*np.sin(o*ph + o*1.7 + .25*np.sin(.5*ph))
    fire = np.clip(np.sin(6*ph), 0, 1)**3*(1+.45*np.sin(1.5*ph)+.3*np.sin(3*ph+1))
    s = s*(1+.22*np.sin(1.5*ph+.6)) + .75*fire*bp(noise(), 300, 5200)
    s = np.tanh(1.9*s)
    body = 1.0*lp(s, 260) + .95*bp(s, 260, 900) + .42*bp(s, 900, 2600) + .22*bp(s, 2600, 6500)
    off = np.ones(N)                                              # throttle lift during each shift
    for ts in (4.9, 8.0, 11.2): off *= 1-.75*np.exp(-((tt-ts-.06)/.045)**2)
    return np.tanh(1.2*norm(body)*off*1.6)/np.tanh(1.92)
eng_fly, eng = engine(te), engine(t)
pops = np.zeros(N)                                                # exhaust crackle on the shifts
for ts in (4.98, 8.08, 11.28):
    for k, dt in enumerate((0, .055, .10, .17)):
        i = int((ts+dt)*SR); L = int(.09*SR); e = np.exp(-np.arange(L)/SR*55)
        pops[i:i+L] += (1-.2*k)*(lp(noise(L), 1700)*1.6 + np.sin(2*np.pi*95*np.arange(L)/SR))*e
mix = np.zeros((N, 2)); pan1 = np.clip(x/9, -1, 1)*.85
rear = 1/(1+np.exp(-x/3))                                         # exhaust is louder once it has passed
g1 = np.clip(4.1/d1, 0, 1)**.85*(.75+.45*rear)
far = np.clip(d1/45, 0, 1); dull = lp(eng_fly, 900)
mix += st((eng_fly*(1-far)+dull*far*1.2)*g1*seg(0), pan1)*.95
mix += st((lp(eng, 2800)*.62+pops*.35)*seg(1), curve([(3,.45),(6,-.15)]))
mix += st((bp(eng, 180, 3800)*.60+pops*.30)*seg(2), curve([(6,.15),(9.5,-.1)]))
d4 = curve([(9.5,1),(10.2,.95),(11.5,.62),(13,.36)])
mix += st((eng*1.0+lp(eng, 220)*.5+pops*.8)*d4*seg(3), curve([(9.5,.1),(13,0)]))

# ---- Tyres and dry leaves
road = lp(noise(), 420)*1.8 + bp(noise(), 500, 1500)*.5
grit = hp(noise(), 2600)*(np.clip(noise(), .80, 1)-.80)*9         # crackle
grit = bp(grit, 2200, 9000)
tl = road*.5+grit*.55
mix += st(tl*g1**1.4*seg(0), pan1)*.9
mix += st(tl*.55*seg(1), np.full(N, .1)) + st(tl*.34*seg(2), np.zeros(N)) + st(tl*d4**1.6*.5*seg(3), np.zeros(N))

# ---- Wind: rush on the moving cameras, a whoosh on the fly-by and at the cuts
for ch in (0, 1):
    w = bp(noise(), 120, 900)*slow(3, .6, 1.2) + bp(noise(), 900, 3500)*.35*slow(5, .4, 1.2)
    mix[:, ch] += w*(.50*seg(1)+.60*seg(2)+.42*curve([(9.5,1),(13,.45)])*seg(3))
    mix[:, ch] += bp(noise(), 250, 4200)*np.exp(-((t-2.40)/.16)**2)*.75
    for c in CUTS[1:4]: mix[:, ch] += bp(noise(), 400, 5000)*np.where(t < c, np.exp((t-c)/.11), np.exp(-(t-c)/.05))*.22
    mix[:, ch] += (bp(noise(), 180, 700)*slow(.8, .3, 1)*.16 + bp(noise(), 2500, 7000)*slow(1.5, .1, 1)*.035)*curve([(0,1),(2,.8),(3,.2),(9.5,.2),(12,.8),(13,1)])
space = np.zeros((int(.9*SR), 2))                                 # short forest echo
for ch in (0, 1):
    n = len(space); space[:, ch] = lp(noise(n), 3200)*np.exp(-np.arange(n)/SR*6.5); space[0, ch] = 0
wet = np.stack([fftconvolve(mix[:, c], space[:, c])[:N] for c in (0, 1)], 1); wet *= np.max(np.abs(mix))/np.max(np.abs(wet))
fx = mix + wet*(.16*(seg(1)+seg(2))+.30*(seg(0)+seg(3)))[:, None]

# ---- Score: low strings-like drone in D minor, pulse, and a deep hit on each cut
mus = np.zeros((N, 2)); chords = [(0,(36.71,73.42,110.0,146.83)),(3,(36.71,73.42,110.0,174.61)),(6,(29.14,58.27,116.54,174.61)),(9.5,(36.71,73.42,146.83,220.0))]
for i, (c0, fr) in enumerate(chords):
    env = np.clip((t-c0)/.35, 0, 1)*np.clip((CUTS[i+1]+.5-t)/.5, 0, 1)
    for k, f in enumerate(fr):
        for ch, det in ((0, -.18), (1, .21)):
            v = sum(np.sin(2*np.pi*(f+det*m)*h*t+m*2+h)/h**1.5 for h in range(1, 7) for m in (-1, 0, 1))
            mus[:, ch] += lp(v, 700)*env*(.05 if k else .075)
beat = np.zeros(N)
for b in np.arange(3, 12.4, .5):
    i = int(b*SR); L = min(int(.32*SR), N-i); q = np.arange(L)/SR; beat[i:i+L] += np.sin(2*np.pi*(46*q+9*(1-np.exp(-q*30))/30*6))*np.exp(-q*13)*(.5 if round(b*2) % 2 else .8)
for c, a in ((3,1),(6,1),(9.5,1.25)):
    i = int(c*SR); L = min(int(1.8*SR), N-i); q = np.arange(L)/SR
    beat[i:i+L] += a*1.5*np.sin(2*np.pi*(34*q+42*(1-np.exp(-q*14))/14))*np.exp(-q*2.6) + a*.5*lp(noise(L), 500)*np.exp(-q*9)
mus += beat[:, None]*.34; mus *= curve([(0,0),(1.2,.7),(3,1),(11.8,1),(13,.25)])[:, None]

def save(n, s):
    s = s*(np.clip(t/.5, 0, 1)*np.clip((DUR-t)/1.1, 0, 1)**.8)[:, None]
    s = hp(s.T, 26).T; s = np.tanh(s/np.percentile(np.abs(s), 99.7)*.95); s = s/np.max(np.abs(s))*.89
    wavfile.write(os.path.join(out, n), SR, (s*32767).astype(np.int16)); return s
rms = lambda s: np.sqrt(np.mean(s**2))
m = mus*(rms(fx)/rms(mus))*.50
full = save("mix_full.wav", fx+m); save("mix_engine.wav", fx)
for i in range(4):
    a = full[int(CUTS[i]*SR):int(CUTS[i+1]*SR)]; print("shot", i+1, "rms dB", round(20*np.log10(rms(a)), 1), "L/R", round(rms(a[:,0])/rms(a[:,1]), 2))
w = int(.1*SR); e = [rms(full[i:i+w]) for i in range(0, 3*SR-w, w)]; print("fly-by loudest at", round(np.argmax(e)*.1+.05, 2), "s; car passes camera at", round(47/20, 2), "s")

f = [np.interp(a, t, np.interp(te, *zip(*rpm_p))/60*6*np.gradient(te, 1/SR)) for a in (1.9, 2.7)]
print("firing pitch before/after pass", [round(q) for q in f])
def peak(sig, a, b):
    q = sig[int(a*SR):int(b*SR)]; w = np.abs(np.fft.rfft(q*np.hanning(len(q)), 1<<17)); fr = np.fft.rfftfreq(1<<17, 1/SR); m = (fr > 450)&(fr < 900); return round(fr[m][np.argmax(w[m])])
print("measured peak", peak(eng_fly, 1.8, 2.0), peak(eng_fly, 2.6, 2.8))
