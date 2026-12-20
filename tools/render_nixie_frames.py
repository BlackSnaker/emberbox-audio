"""Rebuild the lossless Ember lamp atlas after changing tube_svg."""
from pathlib import Path
import sys
import gi

gi.require_version('Gtk','3.0')
gi.require_version('GdkPixbuf','2.0')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gi.repository import GdkPixbuf
from nixie_spectrum import ATLAS, IDLE_LAMP, COLUMNS, FRAME_COUNT, HEIGHT, WIDTH, tube_svg


def main():
    atlas=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,True,8,
                               WIDTH*COLUMNS,HEIGHT*(FRAME_COUNT//COLUMNS))
    for index in range(FRAME_COUNT):
        loader=GdkPixbuf.PixbufLoader.new_with_type('svg')
        loader.write(tube_svg(index/(FRAME_COUNT-1)))
        loader.close()
        loader.get_pixbuf().copy_area(0,0,WIDTH,HEIGHT,atlas,
                                      index%COLUMNS*WIDTH,index//COLUMNS*HEIGHT)
    atlas.new_subpixbuf(0,0,WIDTH,HEIGHT).savev(str(IDLE_LAMP),'png',[],[])
    atlas.savev(str(ATLAS),'png',['compression'],['9'])


if __name__=='__main__':
    main()
