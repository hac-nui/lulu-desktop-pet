"""Nonpersistent frozen-window visual fixture for the existing diagnostic host."""
import json
import time
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from lulu_pet.session_presence import SessionPresence

def start(window, path):
    root = window.root
    window._apply_desktop_options(131,window.display_id,window.confine_screen,window.allow_throw)
    window.life.presence = SessionPresence(lambda: True)
    folder = path.with_suffix('.frames')
    folder.mkdir()
    stream = (folder/'presented.rgb').open('xb')
    cells = []
    paint_state = {}
    render = window.animator.render
    def observe(*args, **kwargs):
        pose = render(*args, **kwargs)
        detail = pose.info.get('daily_detail')
        paint_state.update(eyelid=getattr(kwargs.get('ambient'),'eyelid',0),
                           squash=getattr(kwargs.get('motion'),'squash',0),
                           transformed_size=detail.size if detail is not None else None)
        return pose
    window.animator.render = observe
    metadata = []
    start_at = time.perf_counter()
    width, height = round(192*window.render_scale),round(208*window.render_scale)
    image = tk.PhotoImage(master=root,width=width,height=height)
    def sample():
        if window.closed:
            return
        displayed = window.label.cget('image')
        if displayed:
            image.put('#f7fbff',to=(0,0,width,height))
            root.tk.call(str(image),'copy',str(displayed),'-compositingrule','overlay')
            rgb = root.tk.call(str(image),'data','-format','ppm').split(b'\n',3)[3]
            if len(rgb) != width*height*3:
                raise ValueError('Invalid Tk photo extent')
            stream.write(rgb)
            metadata.append(dict(paint_state))
            cells.append((time.perf_counter()-start_at,window.animator.dense_token,window.companion.action.value))
        root.after(28,sample)
    def finish(event):
        if event.widget is root:
            stream.close()
            (folder/'timeline.json').write_text(json.dumps({'size':[width,height],'frames':cells,'render_state':metadata}),encoding='utf8')
    root.bind('<Destroy>',finish,add='+')
    def offer():
        life=window.life
        now=window._now()
        life.model.configure(replace(life.model.options,water_enabled=True,water_minutes=1,
                                     schedule_enabled=False,weekdays_only=False),now)
        life.tick(now)
        life.model._due['water']=now
        life.model._next_offer_at=now
        life.tick(now)
    def reply():
        window.life.prompt.buttons[('water','done')].invoke()
    def press(event):
        x,y=round(60*window.render_scale),round(145*window.render_scale)
        window.label.event_generate(event,x=x,y=y,rootx=window.label.winfo_rootx()+x,
                                    rooty=window.label.winfo_rooty()+y,time=round(time.perf_counter()*1000)&0x7fffffff)
    root.after(40,sample)
    root.after(3400,offer)
    root.after(6200,reply)
    for at in (11200,18400):
        root.after(at,press,'<ButtonPress-1>')
        root.after(at+110,press,'<ButtonRelease-1>')
