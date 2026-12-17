"""A cover-tinted artist masthead, composed off the GTK thread and cached."""
from collections import OrderedDict
import threading
import math
import shutil
from motion_artwork import MotionRun
from cover_sources import is_motion_url
from functools import lru_cache
from profile_art import ASSETS
import numpy as np
from PIL import Image,ImageOps,ImageFilter,ImageEnhance,ImageDraw
from gi.repository import Gtk,GdkPixbuf,GLib


def portrait_slot(width,height):
    """Leave a stable reading area; the photograph fits entirely to its right."""
    return max(48,round(width*(.46 if width>=1200 else .40)))


def portrait_rect(source_size,width,height):
    """Contain the whole photograph in a generous gallery area, not an avatar."""
    slot=portrait_slot(width,height);inset=20
    scale=min(max(1,slot-2*inset)/source_size[0],max(1,height-2*inset)/source_size[1])
    pw,ph=max(1,round(source_size[0]*scale)),max(1,round(source_size[1]*scale))
    return width-slot+(slot-pw)//2,(height-ph)//2,pw,ph


def atmospheric_backdrop(photo,width,height):
    """Light a small photo field, then enlarge it once; no work on the frame clock."""
    backdrop=Image.new('RGBA',photo.size,(35,41,31,255));backdrop.alpha_composite(photo)
    scale=min(1,960/width);small=(max(1,round(width*scale)),max(1,round(height*scale)))
    field=ImageOps.fit(backdrop.convert('RGB'),small,Image.Resampling.LANCZOS,centering=(.5,.4))
    field=ImageEnhance.Color(field).enhance(1.08)
    # Two optical depths keep the photograph's light and colour without a
    # distracting second face. Broad highlights illuminate the matte surface.
    near=field.filter(ImageFilter.GaussianBlur(max(12,height*.055)*scale))
    far=field.filter(ImageFilter.GaussianBlur(max(44,height*.19)*scale))
    field=Image.blend(near,far,.34)
    rgb=np.asarray(field,dtype=np.float32)
    yy,xx=np.mgrid[0:small[1],0:small[0]].astype(np.float32)
    xx/=max(1,small[0]-1);yy/=max(1,small[1]-1)
    reading_edge=(width-portrait_slot(width,height))/width
    reveal=np.clip((xx-reading_edge+.10)/.38,0,1);reveal=reveal*reveal*(3-2*reveal)
    exposure=(.18+.60*reveal)*(1-.20*(2*yy-1)**2-.08*(2*xx-1)**2)
    ink=np.array((16,23,21),dtype=np.float32)
    rgb=ink+(rgb-ink)*exposure[:,:,None]
    palette=np.asarray(backdrop.convert('RGB').resize((1,1),Image.Resampling.BOX),dtype=np.float32)[0,0]
    reflected=palette/max(1,float(palette.max()))*155+np.array((45,27,4))
    reflected=reflected*.88+np.array((199,155,91))*.12
    luminance=np.asarray(far.convert('L'),dtype=np.float32)/255
    key=np.exp(-.5*(((xx-.66)/.34)**2+((yy-.12)/.86)**2))
    key*=.18+.10*luminance
    bounce=np.exp(-.5*(((xx-.18)/.38)**2+((yy-1.12)/.78)**2))*.055
    # Screen light into the photo rather than laying a flat brown tint over it.
    rgb+=(255-rgb)*(reflected[None,None,:]/255)*key[:,:,None]
    rgb+=(255-rgb)*(reflected/255)*bounce[:,:,None]
    # Keep strong chroma while limiting only bright light beneath the text.
    reading=np.clip((xx-reading_edge+.02)/.15,0,1)
    reading=reading*reading*(3-2*reading)
    luminance=rgb@np.array((.2126,.7152,.0722))
    limit=105+150*reading
    rgb*=np.minimum(1.,limit/np.maximum(luminance,1.))[:,:,None]
    base=Image.fromarray(np.clip(rgb,0,255).astype('uint8'),'RGB').resize((width,height),Image.Resampling.BICUBIC)
    # Fixed neutral grain prevents gradient banding; it never touches the
    # clear portrait and cannot shimmer when a cached banner is reapplied.
    rgb=np.asarray(base,dtype=np.float32)
    grain=np.random.default_rng(73).normal(0,.65,(height,width,1)).astype(np.float32)
    base=Image.fromarray(np.clip(rgb+grain,0,255).astype('uint8'),'RGB').convert('RGBA')
    return base


def glass_mount(base,rect):
    """A shallow, photo-lit glass mount; every highlight stays outside the photo.

    Its refracted field and edge normals are baked once in the worker, not
    evaluated on GTK's frame clock. The same mount is retained by the entrance.
    """
    x,y,pw,ph=rect;outset=8;radius=16
    bounds=(x-outset,y-outset,x+pw+outset-1,y+ph+outset-1)
    fw,fh=pw+2*outset,ph+2*outset
    # Contact shadow and a dark seating seam give the glass a place in the
    # housing without a broad floating drop shadow or decorative metal corners.
    shadow=Image.new('RGBA',base.size)
    ImageDraw.Draw(shadow).rounded_rectangle(tuple(v+(2 if i%2==0 else 3) for i,v in enumerate(bounds)),
                                           radius,fill=(3,8,10,118))
    base=Image.alpha_composite(base,shadow.filter(ImageFilter.GaussianBlur(6)))
    yy,xx=np.mgrid[0:fh,0:fw].astype(np.float32);xx+=.5;yy+=.5
    qx=np.abs(xx-fw/2)-(fw/2-radius);qy=np.abs(yy-fh/2)-(fh/2-radius)
    ox=np.maximum(qx,0);oy=np.maximum(qy,0);length=np.maximum(np.hypot(ox,oy),.0001)
    distance=np.hypot(ox,oy)+np.minimum(np.maximum(qx,qy),0)-radius
    nx=np.where((ox+oy)>0,ox/length,np.where(qx>qy,1.,0.))*np.sign(xx-fw/2)
    ny=np.where((ox+oy)>0,oy/length,np.where(qy>=qx,1.,0.))*np.sign(yy-fh/2)
    key=np.clip(-.56*nx-.74*ny,0,1);bounce=np.clip(.70*nx+.55*ny,0,1)
    depth=-distance
    # A tiny spatial displacement in the atmospheric field reads as clear
    # thickness. Low neutral smoke leaves the source light visible beneath it.
    reflected=base.crop((bounds[0]-2,bounds[1]-1,bounds[2]-1,bounds[3])).convert('RGB')
    rgb=np.asarray(reflected,dtype=np.float32)*.73+np.array((12.,15.,17.))
    crown=np.exp(-.5*((depth-1.05)/.78)**2)
    shoulder=np.exp(-.5*((depth-2.8)/1.35)**2)
    groove=np.exp(-.5*((depth-6.4)/.85)**2)
    rgb+=np.array((255.,231.,190.))*((.09+.30*key)*crown)[:,:,None]
    rgb+=np.array((166.,215.,234.))*(.17*bounce*crown)[:,:,None]
    rgb+=np.array((230.,230.,213.))*(.045*key*shoulder)[:,:,None]
    rgb*=1-(.23*groove)[:,:,None]
    alpha=np.clip(.5-distance,0,1)
    pixels=np.empty((fh,fw,4),dtype=np.uint8)
    pixels[:,:,:3]=np.clip(rgb,0,255).astype('uint8');pixels[:,:,3]=(alpha*255+.5).astype('uint8')
    base.alpha_composite(Image.fromarray(pixels,'RGBA'),bounds[:2])
    seam=Image.new('RGBA',base.size);edge=ImageDraw.Draw(seam)
    # These two hairlines are behind the photograph's actual boundary.
    edge.rectangle((x-2,y-2,x+pw+1,y+ph+1),outline=(184,197,190,34),width=1)
    edge.rectangle((x-1,y-1,x+pw,y+ph),outline=(5,10,12,210),width=1)
    return Image.alpha_composite(base,seam)


def glass_edge(base):
    """A restrained meniscus around the masthead, shared with its cached layer."""
    width,height=base.size
    edge=Image.new('RGBA',base.size);draw=ImageDraw.Draw(edge)
    draw.rounded_rectangle((0,0,width-1,height-1),26,outline=(211,225,226,30),width=1)
    draw.rounded_rectangle((1,1,width-2,height-2),25,outline=(4,10,13,62),width=1)
    # Short soft edge reflections suggest a continuous polished surface rather
    # than a white rectangular border. The central body remains transparent.
    draw.line((27,1,max(28,round(width*.57)),1),fill=(247,229,191,38),width=1)
    draw.line((1,27,1,max(28,round(height*.53))),fill=(181,220,232,27),width=1)
    draw.line((round(width*.64),height-2,width-28,height-2),fill=(170,188,220,19),width=1)
    return Image.alpha_composite(base,edge)


def compose(pixels,width,height,with_atmosphere=False):
    raw,size,alpha,stride=pixels
    photo=Image.frombytes('RGBA' if alpha else 'RGB',size,raw,'raw','RGBA' if alpha else 'RGB',stride).convert('RGBA')
    rect=portrait_rect(photo.size,width,height)
    base=glass_edge(glass_mount(atmospheric_backdrop(photo,width,height),rect))
    # Retain the complete housing under the photographic layer during the
    # artist entrance, so its glass mount cannot pop in after the animation.
    mask=Image.new('L',(width,height));ImageDraw.Draw(mask).rounded_rectangle((0,0,width-1,height-1),26,fill=255)
    base.putalpha(mask)
    # RevealGL consumes Cairo-style premultiplied BGRA. Transparent rounded
    # corners must not retain RGB that could light up the shader's edge mask.
    atmosphere=(width,height,base.tobytes('raw','BGRa')) if with_atmosphere else None
    # All four edges and every source pixel of the contained photograph stay
    # clear: the mount and lighting never cross into this rectangle.
    x,y,pw,ph=rect
    base.alpha_composite(photo.resize((pw,ph),Image.Resampling.LANCZOS),(x,y))
    base.putalpha(mask)
    data=base.tobytes()
    return (data,atmosphere) if with_atmosphere else data


def stage_portrait(size,width,height):
    """Contain a portrait below the navigation, centred between the text columns."""
    scale=min(width*.32/size[0],max(1,height-49)/size[1])
    w,h=max(1,round(size[0]*scale)),max(1,round(size[1]*scale))
    return (width-w)//2,49+(height-49-h)//2,w,h


@lru_cache(maxsize=1)
def stage_light():
    with Image.open(ASSETS/'artist-stage.png') as source:
        return source.convert('RGB')


def artist_backdrop(photo,width,height):
    """Expand the current artwork behind the portrait, dimming the text columns."""
    if not photo.getchannel('A').getbbox():
        return ImageOps.fit(stage_light(),(width,height),Image.Resampling.LANCZOS).convert('RGBA')
    source=Image.new('RGB',photo.size,(20,20,23))
    source.paste(photo,mask=photo.getchannel('A'))
    w=min(width,640)
    h=max(1,round(height*w/width))
    field=ImageOps.fit(source,(w,h),Image.Resampling.LANCZOS,centering=(.5,.36))
    field=field.filter(ImageFilter.GaussianBlur(max(2,w*.038)))
    rgb=np.asarray(ImageEnhance.Color(field).enhance(1.24),dtype=np.float32)
    y,x=np.ogrid[:h,:w]
    focus=np.exp(-((x/w-.5)/.177)**2-((y/h-.38)/.62)**2)
    exposure=(.23+.61*focus)*(1-.96*np.clip((y/h-.64)/.36,0,1)**1.5)
    ink=np.array([9,12,15])
    pixels=ink+(rgb-ink)*exposure[...,None]
    return Image.fromarray(pixels.clip(0,255).astype('uint8')).resize(
        (width,height),Image.Resampling.BICUBIC).convert('RGBA')


def compose_stage(pixels,width,height,viewport,layered=False):
    """Render the full bleed layer and the matching crop for the entrance."""
    full,top=viewport
    depth=height+top+113
    bounds=((full-width)//2,top,(full+width)//2,top+height)
    raw,size,alpha,stride=pixels
    mode='RGBA' if alpha else 'RGB'
    photo=Image.frombytes(mode,size,raw,'raw',mode,stride).convert('RGBA')
    base=artist_backdrop(photo,full,depth)
    atmosphere=(width,height,base.crop(bounds).tobytes('raw','BGRa'))
    x,top,pw,ph=stage_portrait(size,width,depth)
    left=bounds[0]+x
    portrait=photo.resize((pw,ph),Image.Resampling.LANCZOS)
    y,x=np.ogrid[:ph,:pw]
    edge=np.minimum(np.minimum(x,pw-1-x)/(.19*pw),np.minimum(y,ph-1-y)/(.12*ph))
    fade=np.clip(edge,0,1)
    fade=fade*fade*(3-2*fade)
    # A continuous light studio backdrop can be tinted without cutting
    # subjects out of group shots or changing details inside the silhouette.
    rgb=np.asarray(portrait.convert('RGB'),dtype=np.float32)
    border=np.concatenate((rgb[:,0],rgb[:,-1]))
    paper=np.median(border,axis=0)
    if paper.min()>185 and np.mean(np.max(abs(border-paper),axis=1)<28)>.65:
        distance=np.max(abs(rgb-paper),axis=2)
        # Only key out paper connected to the outside of the frame.
        matte=Image.fromarray(((distance<42)*255).astype('uint8'))
        matte=ImageOps.expand(matte,1,fill=255)
        ImageDraw.floodfill(matte,(0,0),128)
        connected=np.asarray(matte)[1:-1,1:-1]==128
        cut=Image.fromarray((connected*255).astype('uint8')).filter(ImageFilter.MaxFilter(5))
        edge=np.asarray(cut)>0
        fade*=np.where(edge,np.clip((distance-14)/124,0,1),1)
        rgb[edge]*=.78
        portrait=Image.merge('RGBA',(*Image.fromarray(rgb.astype('uint8')).split(),portrait.getchannel('A')))
    # Let the lower silhouette disappear before the first track row.
    bottom=np.clip((ph-1-y)/(.31*ph),0,1)
    fade*=bottom*bottom*(3-2*bottom)
    portrait.putalpha(Image.fromarray((fade*np.asarray(portrait.getchannel('A'))).astype('uint8')))
    if not layered:base.alpha_composite(portrait,(left,top))
    # Smoothly merge into the active theme below the album row.
    alpha=Image.new('L',(1,depth+148),255)
    for i in range(148):alpha.putpixel((0,depth+i),round(255*(1-i/147)**2))
    base=ImageOps.expand(base,(0,0,0,148),fill=(9,14,18,255))
    base.putalpha(alpha.resize(base.size))
    if layered:
        # Keep the original portrait fixed. Only the blurred colour field moves.
        pad=max(1,min(320,full//10))
        field=base.resize((full+2*pad,base.height),Image.Resampling.BILINEAR)
        foreground=Image.new('RGBA',base.size)
        foreground.alpha_composite(portrait,(left,top))
        base.alpha_composite(portrait,(left,top))
        return (base.crop(bounds).tobytes(),atmosphere,(full,base.height,foreground.tobytes()),
                (pad,field.tobytes('raw','BGRa')))
    return base.crop(bounds).tobytes(),atmosphere,(full,base.height,base.tobytes())


class BannerCache:
    def __init__(self,pool):self.pool=pool;self.frames=OrderedDict();self.lock=threading.Lock()
    def get(self,key):
        with self.lock:return self.frames.get(key)
    def put(self,key,value):
        with self.lock:
            self.frames[key]=value;self.frames.move_to_end(key)
            while len(self.frames)>4:self.frames.popitem(last=False)
    def clear(self):
        with self.lock:self.frames.clear()


class ArtistField(Gtk.Box):
    """Keep the blurred layer resident and transform it at paint time."""
    # A windowless child follows Gtk.Overlay paint order, including after remap.
    def __init__(self):
        super().__init__(valign=Gtk.Align.START)
        import ctypes as C
        from cover_pause_paint import bindings
        self.controls = ()
        self.c, self.signals, pointer = bindings()
        self.ptr = pointer(self.__gpointer__, None)
        self.callback = C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p,C.c_void_p)(self.paint)
        self.handler = self.signals.g_signal_connect_data(self.ptr,b'draw',self.callback,None,None,0)
        self.surface = self.source = None
        self.connect('destroy', self.detach)

    def detach(self, *_):
        self.signals.g_signal_handler_disconnect(self.ptr,self.handler)
        self.clear()
        self.callback = None

    def clear(self):
        if self.surface:
            self.c.cairo_surface_destroy(self.surface)
        self.surface = self.source = None
        self.hide()

    def mount(self, source, width, height, pad):
        import ctypes as C
        if self.source is source:
            return
        self.clear()
        self.width, self.height, self.pad = width, height, pad
        self.surface = self.c.cairo_image_surface_create(0,width+2*pad,height)
        pixels = self.c.cairo_image_surface_get_data(self.surface)
        if not pixels:
            self.clear()
            return
        if len(source) != (width+2*pad)*height*4:
            self.clear()
            raise ValueError("Invalid artist backdrop dimensions")
        C.memmove(pixels,source,len(source))
        self.c.cairo_surface_mark_dirty(self.surface)
        self.source = source
        self.set_size_request(-1,height)
        self.move_camera(0.,1.)

    def move_camera(self, offset, zoom):
        self.offset, self.zoom = offset, zoom
        self.queue_draw()

    def paint(self, widget, cr, data):
        if not self.surface:
            return False
        c = self.c
        c.cairo_save(cr)
        c.cairo_translate(cr,self.get_allocated_width()*.5,self.height)
        c.cairo_scale(cr,self.zoom,self.zoom)
        c.cairo_set_source_surface(cr,self.surface,-self.width*.5-self.pad-self.offset,-self.height)
        pattern = c.cairo_get_source(cr)
        c.cairo_pattern_set_extend(pattern,3)  # PAD
        c.cairo_pattern_set_filter(pattern,4)  # BILINEAR
        c.cairo_paint(cr)
        c.cairo_restore(cr)
        return True


class ArtistBanner(Gtk.Overlay):
    def __init__(self,content,uri,cache,height,stage=False,*,motion_url=None):
        super().__init__()
        self.stage=stage;self.story=None
        self.materials=[];self.enabled=True;self.failed=self.suspended=False
        self.motion_url=motion_url if is_motion_url(motion_url) else None
        self.motion_run=None;self.motion_frame=None;self.motion_tick=0
        self.field=None;self.drift_tick=0;self.offset=None
        self.backdrop=None;self.scene=None
        self.adjustment=None;self.scroll_handler=None
        self.uri=uri;self.cache=cache;self.pixels=None;self.key=None;self.closed=False;self.content=content
        self.atmosphere=None
        self.get_style_context().add_class('stage-artist-banner')
        self.minimum_height=height;self.photo_area_width=0;self.height_idle=0;self.requested_height=height
        self.base=Gtk.Box();self.base.set_size_request(-1,height);self.add(self.base)
        self.background=Gtk.Image();self.background.set_halign(Gtk.Align.FILL);self.background.set_valign(Gtk.Align.FILL)
        self.add_overlay(self.background);self.set_overlay_pass_through(self.background,True)
        if stage:
            shine=self.shine=Gtk.Box()
            shine.get_style_context().add_class('artist-light')
            self.add_overlay(shine)
            self.set_overlay_pass_through(shine,True)
        content.get_style_context().add_class('stage-artist-banner-content')
        content.set_valign(Gtk.Align.FILL);self.add_overlay(content)
        self.source_image=Gtk.Image()
        self.connect('get-child-position',self.position_content)
        self.connect('size-allocate',lambda *_:self.render())
        self.connect('destroy',self.close)

    def visible_portrait(self):
        width,height=self.get_allocated_width(),self.get_allocated_height()
        if not self.stage or not self.key or not self.key[3]:
            return portrait_rect(self.pixels[1],width,height)
        top=self.key[3][1]
        x,y,w,h=stage_portrait(self.pixels[1],width,height+top+113)
        start=max(0,y-top)
        return x,start,w,max(1,min(height,y+h-top)-start)

    def mount_scene(self,backdrop,adjustment):
        self.backdrop=backdrop
        self.adjustment=adjustment
        self.scroll_handler=adjustment.connect('value-changed',self.sync_scene)
        self.connect('map',self.sync_scene)
        self.connect('unmap',lambda *_:self.detach_scene())

    def stop_motion(self):
        if self.motion_tick:
            self.remove_tick_callback(self.motion_tick)
            self.motion_tick=0
        if self.motion_run:
            self.motion_run.close()
            self.motion_run=None
        self.motion_frame=None

    def stop_drift(self):
        if self.drift_tick:
            self.remove_tick_callback(self.drift_tick)
            self.drift_tick=0
        layer=getattr(self.backdrop,'artist_field',None)
        if layer and self.field is not None and layer.source is self.field:
            layer.clear()
        self.offset=None

    def release_materials(self):
        for material in self.materials:material.close()
        self.materials.clear()

    def drift(self,widget,clock):
        elapsed=(clock.get_frame_time()-self.drift_start)/1_000_000
        self.offset=self.pad*math.sin(elapsed*math.tau/9)
        zoom=1+.03*(1-math.cos(elapsed*math.tau/12))
        self.backdrop.artist_field.move_camera(self.offset,zoom)
        return True

    def detach_scene(self):
        self.stop_drift()
        self.release_materials()
        if self.backdrop and self.backdrop.get_pixbuf() in (self.scene,self.motion_frame):
            self.backdrop.hide()
            self.backdrop.clear()
        self.stop_motion()

    def advance_motion(self,*_):
        run=self.motion_run
        frame=run.take_frame()
        if frame is not None:
            self.motion_frame=frame
            self.backdrop.set_from_pixbuf(frame)
        elif run.finished:
            self.motion_tick=0
            self.motion_url=None
            self.stop_motion()
            self.sync_scene()
            return False
        return True

    def sync_scene(self,*_):
        if self.closed or not self.get_mapped() or not self.scene:return
        fade=max(0.,1-self.adjustment.get_value()/max(1,self.minimum_height*.75))
        if self.motion_url and fade and self.get_settings().get_property('gtk-enable-animations'):
            full,top=self.key[3]
            width=min(1024,full,(self.key[2]+top+113)*16//9)//32*32
            if self.motion_run and self.motion_run.size!=width:self.stop_motion()
            if not self.motion_run and width:
                executable=shutil.which('ffmpeg')
                if executable:
                    self.motion_run=MotionRun(executable,self.motion_url,width,0,True,banner_height=width*9//16)
                    self.motion_tick=self.add_tick_callback(self.advance_motion)
        elif self.motion_run:self.stop_motion()
        if self.field and fade:
            layer=self.backdrop.artist_field
            if not self.materials:
                from winter_surface_cache import MaterialCache
                widgets=list(layer.controls)
                if self.story:widgets.append(self.story)
                def collect(node):
                    if isinstance(node,Gtk.Button):widgets.append(node)
                    elif isinstance(node,Gtk.Box):
                        for child in node.get_children():collect(child)
                collect(self.content)
                self.materials=[MaterialCache(widget,self) for widget in widgets]
            layer.mount(self.field,self.scene.get_width(),self.scene.get_height(),self.pad)
            if not self.get_settings().get_property('gtk-enable-animations'):
                if self.drift_tick:
                    self.remove_tick_callback(self.drift_tick)
                    self.drift_tick=0
                layer.move_camera(0.,1.)
            elif not self.drift_tick:
                self.offset=0.
                self.drift_start=self.get_frame_clock().get_frame_time()
                self.drift_tick=self.add_tick_callback(self.drift)
            layer.set_opacity(fade)
            layer.show()
        elif self.field:self.stop_drift()
        frame=self.motion_frame or self.scene
        if self.backdrop.get_pixbuf() is not frame:self.backdrop.set_from_pixbuf(frame)
        self.backdrop.set_opacity(fade)
        self.backdrop.set_visible(fade>0)

    def position_content(self,_overlay,widget,area):
        if widget is self.story:
            width=self.get_allocated_width()
            area.width=max(1,round(width*.305))
            area.x=width-area.width
            area.height=max(1,widget.get_preferred_height_for_width(area.width)[1])
            area.y=max(0,(self.get_allocated_height()-area.height)//2)
            return True
        if widget is not self.content:return False
        width,height=self.get_allocated_width(),self.get_allocated_height()
        self.photo_area_width=portrait_slot(width,height) if self.uri else 0
        if self.stage:self.photo_area_width=round(width*(.66 if self.uri else .37))+3
        area.x=0;area.width=max(1,width-self.photo_area_width)
        needed=self.content.get_preferred_height_for_width(area.width)[1]
        # Overlay children otherwise take their natural width even when that
        # would put the controls across the photo. Reserve its space before
        # allocating text, and allow a wrapped heading to grow the masthead.
        desired=max(self.minimum_height,needed)
        if self.story:
            desired=max(desired,self.story.get_preferred_height_for_width(max(1,round(width*.305)))[1])
        self.requested_height=desired
        if self.base.get_size_request()[1]!=desired and not self.height_idle:
            # GTK can drop a resize queued from inside size allocation. Apply
            # the new request outside it, before the following frame's layout.
            self.height_idle=GLib.idle_add(self.resize_content,priority=GLib.PRIORITY_DEFAULT)
        area.y=max(0,(height-needed)//2);area.height=needed
        return True

    def resize_content(self):
        self.height_idle=0
        if not self.closed:
            self.base.set_size_request(-1,self.requested_height);self.queue_resize()
        return False

    def set_photo(self,pixels):
        if self.closed or not pixels:return
        self.pixels=(bytes(pixels.get_pixels()),(pixels.get_width(),pixels.get_height()),pixels.get_has_alpha(),pixels.get_rowstride())
        self.key=None
        self.render()

    def render(self):
        width,height=self.get_allocated_width(),self.get_allocated_height()
        if self.closed or width<10 or height<10:return
        width=min(3840,width);height=min(600,height)
        if not self.pixels and not self.backdrop:return
        viewport=None
        if self.backdrop:
            window=self.get_toplevel()
            full=max(width,min(4096,window.get_allocated_width()))
            pos=self.translate_coordinates(window,0,0)
            top=round(pos[1]+self.adjustment.get_value()) if pos else 150
            viewport=(full,max(0,min(300,top)))
        layered=bool(self.pixels and not self.motion_url and getattr(self.backdrop,'artist_field',None))
        key=((self.uri,self.pixels[1]) if self.pixels else None,width,height,viewport,layered)
        if key==self.key:return
        self.key=key;cached=self.cache.get(key)
        if cached:self.apply(key,cached);return
        pixels=self.pixels or (bytes(4),(1,1),True,4)
        if viewport:future=self.cache.pool.submit(compose_stage,pixels,width,height,viewport,layered)
        else:future=self.cache.pool.submit(compose,pixels,width,height,True)
        def done(result):
            try:data=result.result()
            except Exception:return
            self.cache.put(key,data);GLib.idle_add(self.apply,key,data,priority=GLib.PRIORITY_DEFAULT)
        future.add_done_callback(done)

    def apply(self,key,data):
        if not self.closed and self.key==key:
            if self.backdrop:
                self.stop_drift()
                self.field=None
                data,ambient,(w,h,raw),*layers=data
                # The moving field replaces the full-width animated CSS glow.
                if self.stage:self.shine.set_visible(not layers)
                if not layers:self.release_materials()
                if layers:
                    self.pad,self.field=layers[0]
                self.atmosphere=ambient if self.pixels or not self.uri else None
                self.scene=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(raw),GdkPixbuf.Colorspace.RGB,True,8,w,h,w*4)
                self.background.set_opacity(0.)
                self.get_style_context().add_class('full-bleed')
                self.sync_scene()
            else:data,self.atmosphere=data
            self.background.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(data),GdkPixbuf.Colorspace.RGB,True,8,key[1],key[2],key[1]*4))
        return False

    def close(self,*_args):
        if self.scroll_handler:self.adjustment.disconnect(self.scroll_handler)
        self.detach_scene();self.scene=None;self.field=None
        self.closed=True;self.pixels=None;self.atmosphere=None;self.source_image.destroy()
        if self.height_idle:GLib.source_remove(self.height_idle);self.height_idle=0
