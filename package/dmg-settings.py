# dmgbuild settings for the DENBOX AI disk image. Values come from build.command with -D.
import os.path
app = defines['app']
files = [app, defines['readme']]
symlinks = {'Applications': '/Applications'}
format = 'UDZO'
filesystem = 'HFS+'
background = defines['background']   # background@2x.png next to it is picked up for Retina screens
window_rect = ((200, 120), (660, 420))
default_view = 'icon-view'
show_status_bar = show_tab_view = show_toolbar = show_pathbar = show_sidebar = False
icon_size = 112
text_size = 13
icon_locations = {os.path.basename(app): (170, 215), 'Applications': (490, 215), 'READ ME FIRST.txt': (580, 330)}
