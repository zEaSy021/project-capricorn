"""Time-based animation in the model sheet's coordinate system."""
from math import atan2, cos, degrees, exp, hypot, pi, sin, sqrt
from random import Random

TAU=2*pi
STRIDE=108.0
CONTACT=.57
SPEED=78.0


def clamp(x,lo=0.,hi=1.):
    return min(hi,max(lo,x))


def ease(x):
    x=clamp(x)
    return x*x*(3-2*x)


class Spring:
    """Closed-form critically damped response, independent of the paint rate."""
    def __init__(self,x=0.):
        self.x=x
        self.v=0.

    def follow(self,target,speed,dt):
        d=self.x-target
        s=self.v+speed*d
        a=exp(-speed*dt)
        self.x=target+(d+dt*s)*a
        self.v=(self.v-speed*s*dt)*a
        return self.x


def foot_path(cycle):
    """Advance the root at constant speed. Cancel it during ground contact."""
    u=cycle%1.
    push=ease((u-CONTACT)/(1-CONTACT))
    x=STRIDE*(CONTACT/2-u+push)
    swing=clamp((u-CONTACT)/(1-CONTACT))
    lift=sin(pi*swing)**2*(14+4*sin(TAU*swing))
    return x,lift


def solve_leg(hip,knee,tip,target,bend):
    """Two bone IK. Returns upper and relative lower rotation in degrees."""
    a,b=knee[0]-hip[0],knee[1]-hip[1]
    c,d=tip[0]-knee[0],tip[1]-knee[1]
    x,y=target[0]-hip[0],target[1]-hip[1]
    l1,l2=hypot(a,b),hypot(c,d)
    dist=clamp(hypot(x,y),abs(l1-l2)+.001,l1+l2-.001)
    along=(dist*dist+l1*l1-l2*l2)/(2*dist)
    off=bend*sqrt(max(0,l1*l1-along*along))
    upper=atan2(y,x)-atan2(off,along)
    lower=atan2(y,x)+atan2(off,dist-along)
    rot=upper-atan2(b,a)
    return degrees(rot),degrees(lower-atan2(d,c)-rot)


class Motion:
    def __init__(self,pose='quiet',seed=None):
        self.rng=Random(seed)
        self.t=self.cycle=0.
        self.channels={'seat':Spring(float(pose=='sit'))}
        self.next_blink=self.rng.uniform(1.,3.4)
        self.double=False
        self.glance_time=0.
        self.glance=(0.,0.)
        self.velocity=0.
        self.mouth_until=0.
        self.syllable=0.
        self.last_state='idle'
        self.reaction=0.
        self.update(0.,'idle',pose,(0.,0.))

    def follow(self,k,target,rate,dt):
        if k not in self.channels:
            self.channels[k]=Spring()
        return self.channels[k].follow(target,rate,dt)

    def words(self,text):
        # Pace the mouth with visible text. Long network pauses close it.
        if not text:
            return
        self.mouth_until=min(self.t+.38,max(self.t,self.mouth_until)+.043*len(text))
        if text.rstrip().endswith(('.',',','!','?',':')):
            self.mouth_until=min(self.mouth_until,self.t+.09)

    def eyelids(self):
        dt=self.t-self.next_blink
        if dt<0:
            return 1.
        if dt<.055:
            return 1.-ease(dt/.055)
        if dt<.084:
            return 0.
        if dt<.195:
            return ease((dt-.084)/.111)
        self.double=not self.double and self.rng.random()<.19
        self.next_blink=self.t+(.12 if self.double else self.rng.uniform(2.15,5.25))
        return 1.

    def update(self,dt,mood,pose,cursor,walk=0.,pull=0.):
        self.t+=dt
        t=self.t
        f=lambda k,x,r:self.follow(k,x,r,dt)
        if self.last_state!=mood:
            self.last_state=mood
            self.reaction=t
        elapsed=t-self.reaction
        self.mood=mood
        self.seat=f('seat',float(pose=='sit'),10.)
        self.velocity=f('speed',walk,10.)
        self.cycle=(self.cycle+abs(self.velocity)*SPEED*dt/STRIDE)%1
        self.walk=abs(self.velocity)
        self.facing=f('face',1. if self.velocity>=0 else -1.,28.)
        self.step=sin(TAU*self.cycle)*self.velocity
        self.impact=cos(2*TAU*(self.cycle-.055))*self.walk
        self.pull=f('pull',clamp(pull,-1,1),20.)
        self.peek=f('peek',float(pose=='peek'),8.)
        self.sleep=f('sleep',float(mood=='sleep'),5.)
        self.curious=f('curious',float(mood=='curious'),11.)
        self.listen=f('listen',float(mood=='listen'),12.)
        self.think=f('think',float(mood=='think'),9.)
        self.talk=f('talk',float(mood in ('talk','laugh')),14.)
        self.joy=f('joy',float(mood in ('joy','laugh')),13.)
        self.startle=f('startle',float(mood=='surprise'),22.)
        self.bored=f('bored',float(mood=='bored'),5.)
        if t>=self.glance_time:
            self.glance=(self.rng.uniform(-.17,.17),self.rng.uniform(-.13,.13))
            self.glance_time=t+self.rng.uniform(.8,2.4)
        x,y=cursor
        glance=self.think*.79
        x=clamp(x*(1-glance)+.62*glance+self.glance[0],-1,1)
        y=clamp(y*(1-glance)-.99*glance+self.glance[1],-1,1)
        self.look=(f('eye_x',x,48.),f('eye_y',y,48.))
        self.aim=(f('turn',x,11.),f('nod',y,10.))
        self.blink=max(.045,self.eyelids()*(1-.96*self.sleep-.44*self.bored))
        self.breath=sin(t*1.83+.28*sin(.67*t))+.17*sin(3.66*t+.4)
        self.drift=sin(1.09*t)+.26*sin(2.37*t+.3)
        self.weight=f('weight',self.drift*(1-self.walk)+self.step,7.)
        speaking=mood=='talk' and t<self.mouth_until
        self.syllable+=dt*(22+5*sin(6.7*t))
        jaw=.18+.82*(.5+.5*sin(self.syllable))
        self.mouth=f('mouth',jaw if speaking or mood=='laugh' else .7*self.startle,38.)
        self.bounce=self.joy*exp(-3.2*elapsed)*sin(11*elapsed-.8) if mood in ('joy','laugh') else 0.
        self.speech_beat=self.talk*(.5*sin(6.5*t)+.22*sin(10.2*t+.35))*(.4+self.mouth)
        self.lean=1.6*self.weight+.72*self.breath+1.4*self.step-3*self.pull
        self.tilt=(1.03*self.breath+3.1*self.aim[0]+7*self.curious-4*self.joy+
                   6*self.sleep-4.2*self.think+2*self.listen+3*self.speech_beat-
                   4*self.startle+2*self.bored-2*self.pull)
        self.tilt=f('tilt',self.tilt,19.)
        # The tips trail head acceleration and settle independently.
        rotation=self.tilt+self.lean
        self.hair_l=clamp(f('hair_l',rotation,8.)-rotation+1.4*sin(1.95*t-.8),-5,5)
        self.hair_r=clamp(f('hair_r',rotation,6.)-rotation+1.5*sin(2.15*t-1.6),-5,5)
        self.hand=f('hand',self.joy*20+self.startle*7+4*self.listen-
                    self.step*10+2.7*self.breath+6*self.speech_beat,13.)
        self.wrist=f('wrist',self.hand,8.)
        self.fingers=f('fingers',self.wrist,6.)
        self.arm=f('arm',self.step*11-6*self.startle-3.1*self.joy+
                   1.65*sin(1.87*t-.9)-3*self.speech_beat,10.)
        self.elbow=f('elbow',self.arm,7.)
        self.hip_y=(1-self.walk)*(-2.2*self.breath-2.8*self.bounce-2.7*self.startle)+self.walk*7.6+1.85*self.impact
        self.hip_x=1.45*self.weight+2.5*self.pull
        self.hair_lift=f('lift',self.hip_y,8.)-self.hip_y

    def leg(self,hip,knee,tip,offset):
        x,lift=foot_path(self.cycle+offset)
        # Keep the trailing leg inside reach despite the asymmetric boots.
        target=(tip[0]+x*self.facing-(18 if offset else -2)-self.hip_x,
                526-self.hip_y-lift)
        a,b=solve_leg(hip,knee,tip,target,1)
        c,d=solve_leg(hip,knee,tip,target,-1)
        mix=ease(.5+.5*self.facing)
        return (a*mix+c*(1-mix))*self.walk,(b*mix+d*(1-mix))*self.walk
