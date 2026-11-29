"""Opt-in bounded body tosses using the existing Pymunk fixed-step engine."""

from collections import deque
from math import hypot, tanh

import pymunk

from lulu_pet.displays import Rect
from lulu_pet.movement import Point


class PointerTrail:
    def __init__(self):
        self.samples=deque(maxlen=32)
        self.last_moved=float("-inf")

    def add(self,now,point):
        if self.samples and hypot(point.x-self.samples[-1][1].x,point.y-self.samples[-1][1].y)>=1:
            self.last_moved=now
        self.samples.append((now,point))
        while self.samples and now-self.samples[0][0]>0.2:self.samples.popleft()

    def release(self,now,scale):
        points=[(t,p) for t,p in self.samples if now-t<=0.16]
        if len(points)<2 or now-self.last_moved>0.13:return None
        elapsed=points[-1][0]-points[0][0]
        if elapsed<0.025:return None
        vx=(points[-1][1].x-points[0][1].x)/elapsed
        vy=(points[-1][1].y-points[0][1].y)/elapsed
        speed=hypot(vx,vy)
        if speed<500*scale:return None
        capped=1200*scale*tanh(speed/(1200*scale))
        return vx/speed*capped,vy/speed*capped


class PetToss:
    fixed_step=1/120

    def __init__(self,origin,velocity,area: Rect,size,now,scale,*,lift_started_at=None):
        self.width,self.height=size
        self.area=area
        self.started_at=self.last_at=now
        self.lift_started_at = now if lift_started_at is None else lift_started_at
        self.deadline=now+3.2
        self.accumulator=0.0
        self.physics_steps=0
        self.active=True
        self.landed=False
        self.space=pymunk.Space()
        self.space.gravity=(0,1400*scale)
        self.space.damping=0.75
        self.body=pymunk.Body(1,float("inf"))
        origin=area.clamp(origin,*size)
        self.body.position=(origin.x+self.width/2,origin.y+self.height/2)
        self.body.velocity=velocity
        shape=pymunk.Poly.create_box(self.body,size)
        shape.elasticity=0.4
        shape.friction=0.95
        self.space.add(self.body,shape)
        corners=[(area.x,area.y),(area.right,area.y),(area.right,area.bottom),(area.x,area.bottom)]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            wall=pymunk.Segment(self.space.static_body,a,b,0)
            wall.elasticity=0.5
            wall.friction=0.95
            self.space.add(wall)

    @property
    def position(self):
        point=Point(round(self.body.position.x-self.width/2),round(self.body.position.y-self.height/2))
        return self.area.clamp(point,self.width,self.height)

    def advance(self,now):
        if not self.active:return
        dt=max(0,min(0.1,now-self.last_at))
        self.last_at=now
        self.accumulator+=dt
        while self.accumulator+1e-9>=self.fixed_step:
            self.space.step(self.fixed_step)
            self.accumulator-=self.fixed_step
            self.physics_steps+=1
        near_floor=self.position.y+self.height>=self.area.bottom-2
        self.landed=self.landed or near_floor
        if now>=self.deadline or near_floor and self.body.velocity.length<20:
            self.cancel()

    def shift_clock(self,delta):
        self.started_at+=delta
        self.lift_started_at+=delta
        self.last_at+=delta
        self.deadline+=delta

    def cancel(self):
        self.active=False
        self.body.velocity=(0,0)
