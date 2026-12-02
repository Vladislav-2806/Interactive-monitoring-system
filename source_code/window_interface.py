import dearpygui.dearpygui as dpg
import math
from telemetry_gen import*
from func_manager import*
import time
import os
import sys
import subprocess
import pygame

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from datetime import datetime as _dt

_pygame_ready = [False]
_noti_sound = [None]

DISPATCH_CENTER = (56.8389, 60.6057)

MAP_STATUS_COLOR = {
    "OK":       (0, 180, 70),
    "MEDIUM":   (180, 180, 70),
    "CRITICAL": (180, 0, 70),
}

_MAP_PING_MED,  _MAP_PING_CRIT  = 90, 200
_MAP_DOWN_MED,  _MAP_DOWN_CRIT  = 50, 10
_MAP_UP_MED,    _MAP_UP_CRIT    = 10, 2
_MAP_LOSS_MED,  _MAP_LOSS_CRIT  = 3, 10
_MAP_JIT_MED,   _MAP_JIT_CRIT   = 30, 60

dark_theme = {"Page_Bgr": (16, 18, 24),
              "Card_Bgr": (28, 31, 40),
              "Card_Brdr": (46, 51, 64),
              "Main_Text": (240, 242, 246),
              "Notmain_text": (170, 176, 188),
              "Dark_text": (120, 126, 138)}

light_theme = {"Page_Bgr": (246, 247, 249),
              "Card_Bgr": 	(255, 255, 255),
              "Card_Brdr": 	(228, 231, 236),
              "Main_Text": 	(24, 26, 32),
              "Notmain_text": (108, 114, 126),
              "Dark_text": 	(108, 114, 126)}

selected_theme = dark_theme

mouse_on_card = 0

card_open_animation = -1
open_gravity_direction = -1
open_gravity = 0
open_steps = [0, 0, 0, 0]

noti_table_params = []
recomd_table_params = []

sound_enabled = 1

card_close_animation = -1
close_gravity_direction = -1
close_gravity = 0
close_steps = [0, 0, 0, 0]

showing_card = 0

mouse_on_close_btn = 0

now_routers = 0

card_slow_showing = 255

btn_back_light=0
btn_back_light_gravity=0

change_theme = 0

routers_scroll_coord = 0

_known_notif_ids = [set()]

copy_coords = []

intro_start_time = None
intro_play = 1
intro_finished = 0

program_start_time = time.perf_counter()

filts_states = [0, 0, 0]

mouseCoords = [0, 0]
click = 0

time_count = 1

reserv_copy_coords = []
hist_table_params = []

_excel_selected = [0]
_excel_status = [""]

card_coords = []
cards_lightning = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
cards_lightning_gravity = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]

rows = generate_telemetry(n_routers=10, n_measurements=30, seed=42)
by_router = group_by_router(rows)

completed_notification = []

# ИНТЕРФЕЙС

def on_wheel(sender, app_data, user_data):
    global routers_scroll_coord, now_routers, card_open_animation, hist_table_params, noti_table_params, recomd_table_params
    # нормализуем: больше 0 — вверх, меньше 0 — вниз
    delta = 1 if app_data > 0 else -1

    if(card_open_animation==6):
        if(delta==-1):
            if(180+67+50*(len(now_routers)-1)-routers_scroll_coord+delta*20>515): routers_scroll_coord -= delta*20
            else: routers_scroll_coord = 180+67+50*(len(now_routers)-1)-515
        else:
            if(180+67-routers_scroll_coord-delta*20<200): routers_scroll_coord -= delta*20
            else: routers_scroll_coord = 180+67-247
    if(card_open_animation==4):
        if(delta==-1):
            if(180+67+60*(len(hist_table_params))-routers_scroll_coord+delta*20>515): routers_scroll_coord -= delta*20
            else: routers_scroll_coord = 180+67+60*(len(hist_table_params))-515
        else:
            if(180+67-routers_scroll_coord-delta*20<200): routers_scroll_coord -= delta*20
            else: routers_scroll_coord = 180+67-247
    if(card_open_animation==5):
        if(delta==-1):
            if(180+67+60*(len(noti_table_params))-routers_scroll_coord+delta*20>515): routers_scroll_coord -= delta*20
            else: routers_scroll_coord = 180+67+60*(len(noti_table_params))-515
        else:
            if(180+67-routers_scroll_coord-delta*20<200): routers_scroll_coord -= delta*20
            else: routers_scroll_coord = 180+67-247
    if(card_open_animation==8):
        if(delta==-1):
            if(180+67+70*(len(recomd_table_params))-routers_scroll_coord+delta*20>515): routers_scroll_coord -= delta*20
            else: routers_scroll_coord = 180+67+70*(len(recomd_table_params))-515
        else:
            if(180+67-routers_scroll_coord-delta*20<200): routers_scroll_coord -= delta*20
            else: routers_scroll_coord = 180+67-247

def on_click1():
    global filts_states, routers_scroll_coord
    dpg.set_value("period", "Период")

    dpg.set_value("adress", "Адрес")

    dpg.set_value("status", "Статус")

    filts_states = [0, 0, 0]
    routers_scroll_coord = 0

def on_select():
    global filts_states, routers_scroll_coord
    if(dpg.get_value("period")!="Период"): filts_states[0] = dpg.get_value("period")
    
    if(dpg.get_value("adress")!="Адрес"): filts_states[1] = dpg.get_value("adress")
    
    if(dpg.get_value("status")!="Статус"): filts_states[2] = dpg.get_value("status")
    
    routers_scroll_coord = 0

def mouse_manager():
    global mouse_on_card, card_open_animation, open_steps, mouse_on_close_btn, card_close_animation, selected_theme, dark_theme, light_theme, change_theme, mouseCoords, click
    global routers_scroll_coord

    mx, my = dpg.get_mouse_pos(local=False)          # глобальные координаты
    rect_min = dpg.get_item_rect_min("cnv")          # где холст начинается на экране
    lx = mx - rect_min[0]
    ly = my - rect_min[1]

    mouseCoords = [lx, ly]
    click = dpg.is_mouse_button_clicked(dpg.mvDir_Left)

    mouse_on_card = 0
    mouse_on_close_btn = 0

    for card_pos in card_coords:
        if(card_open_animation==-1 and card_pos[0][0]<mouseCoords[0]<card_pos[1][0] and card_pos[0][1]<mouseCoords[1]<card_pos[1][1]):
            mouse_on_card = card_coords.index(card_pos)+1

            if(click and card_open_animation==-1 and mouse_on_card>1):
                card_open_animation = mouse_on_card
                routers_scroll_coord = 0

    # при открытии карточки

    if(card_open_animation>0 and window_size[0]-210<mouseCoords[0]<window_size[0]-80 and window_size[1]-130<mouseCoords[1]<window_size[1]-80):
        mouse_on_close_btn = 1

        if(click and showing_card):
            card_close_animation = -2

def get_program_worktime():
    global program_start_time, rows, by_router, time_count

    time_count = 1+int(time.perf_counter()-program_start_time)
    if(time_count>30): time_count = 30

    rows = generate_telemetry(n_routers=10, n_measurements=time_count, seed=42)
    by_router = group_by_router(rows)

    return int(time.perf_counter()-program_start_time)

def play_intro_animation(font1):
    global intro_start_time, intro_finished
    if intro_finished:
        return

    if intro_start_time is None:
        intro_start_time = time.time()

    w, h = dpg.get_item_rect_size("cnv")
    if w == 0 or h == 0:
        w, h = dpg.get_viewport_width(), dpg.get_viewport_height()
    cx, cy = w / 2, h / 2

    # Тайминги этапов
    T_PAUSE_START = 0.30
    T_MOVE_RIGHT  = 0.50
    T_MOVE_LEFT   = 0.65
    T_HOLD        = 0.40
    T_FADE        = 0.50

    elapsed = time.time() - intro_start_time
    alpha = 255

    if elapsed < T_PAUSE_START:
        pos_x, mask_x = cx, cx + 310
    elif elapsed < T_PAUSE_START + T_MOVE_RIGHT:
        t = (elapsed - T_PAUSE_START) / T_MOVE_RIGHT
        ease = t * t * (3 - 2 * t)
        pos_x, mask_x = cx + 230 * ease, cx + 310
    elif elapsed < T_PAUSE_START + T_MOVE_RIGHT + T_MOVE_LEFT:
        t = (elapsed - (T_PAUSE_START + T_MOVE_RIGHT)) / T_MOVE_LEFT
        ease = t * t * (3 - 2 * t)
        pos_x = (cx + 230) - 425 * ease
        mask_x = pos_x - 55
    elif elapsed < T_PAUSE_START + T_MOVE_RIGHT + T_MOVE_LEFT + T_HOLD:
        pos_x, mask_x = cx - 195, cx - 250
    elif elapsed < T_PAUSE_START + T_MOVE_RIGHT + T_MOVE_LEFT + T_HOLD + T_FADE:
        pos_x, mask_x = cx - 195, cx - 250
        fade_t = (elapsed - (T_PAUSE_START + T_MOVE_RIGHT + T_MOVE_LEFT + T_HOLD)) / T_FADE
        alpha = int(255 * (1.0 - fade_t))
    else:
        intro_finished = True
        return

    bg = (37, 37, 38, alpha)

    # 1. Подложка на весь канвас
    dpg.draw_rectangle((0, 0), (w, h), color=bg, fill=bg, parent="cnv")

    # 2. Увеличенный текст "Ваше лого"
    t = dpg.draw_text((cx - 135, cy - 32), "Ваше лого", color=(255, 255, 255, alpha), size=64, parent="cnv")
    dpg.bind_item_font(t, font1)

    t2 = dpg.draw_text((cx - 135, cy - 32), "Ваше лого", color=(255, 255, 255, alpha), size=64, parent="cnv")
    dpg.bind_item_font(t2, font1)

    # 3. Увеличенная шторка
    if mask_x > cx - 280:
        dpg.draw_rectangle((cx - 280, cy - 55), (mask_x+80, cy + 55), color=bg, fill=bg, parent="cnv")

    # 4. Увеличенный логотип (88x88)
    dpg.draw_image("logo", (pos_x - 44, cy - 44), (pos_x + 44, cy + 44), color=(255, 255, 255, alpha), parent="cnv")

    # 5. Дисклеймер внизу экрана
    sub_text = "Данное ПО не является официальным продуктом «Ваше лого» и разработано в рамках хакатона"
    sub_t = dpg.draw_text(
        (cx - 365, h - 40),
        sub_text,
        color=(100, 100, 100, alpha),
        size=15,
        parent="cnv"
    )
    dpg.bind_item_font(sub_t, font1)

def update_rect_physics(padding, rect_coords, velocities, gravity=0.15, damping=0.42):
    win_w, win_h = window_size
    
    # Целевые границы с учётом padding
    targets = [
        padding,          # left
        padding,          # top
        win_w - padding,  # right
        win_h - padding   # bottom
    ]
    
    steps = []
    
    for i in range(4):
        dist = targets[i] - rect_coords[i]
        
        # Если мы уже почти на месте и скорость почти нулевая — фиксируем точное попадание
        if abs(dist) < 1.2 and abs(velocities[i]) < 1.2:
            steps.append(dist)
            continue
            
        # 1. Притяжение (гравитация): тянет сторону к цели пропорционально расстоянию
        force = dist * gravity
        
        # 2. Обновляем скорость: прибавляем ускорение и умножаем на трение (damping)
        vel = (velocities[i] + force) * damping
        
        steps.append(vel)
        
    return steps

def update_rect_close_physics(target_coords, rect_coords, velocities, gravity=0.15, damping=0.42):
    steps = []
    
    for i in range(4):
        dist = target_coords[i] - rect_coords[i]
        
        # Если мы уже почти на месте и скорость почти нулевая — фиксируем точное попадание
        if abs(dist) < 1.2 and abs(velocities[i]) < 1.2:
            steps.append(dist)
            continue
            
        # 1. Притяжение (гравитация): тянет сторону к цели пропорционально расстоянию
        force = dist * gravity
        
        # 2. Обновляем скорость: прибавляем ускорение и умножаем на трение (damping)
        vel = (velocities[i] + force) * damping
        
        steps.append(vel)
        
    return steps

def animate_card_light(card_num):
    global open_gravity_direction, open_gravity, open_steps

    light_x1 = card_coords[card_num][0][0]
    light_y1 = card_coords[card_num][0][1]

    light_x2 = card_coords[card_num][1][0]
    light_y2 = card_coords[card_num][1][1]

    for i in range(50, 0, -1):
        back_light = cards_lightning[card_num]*(3/i/i)

        dpg.draw_rectangle((light_x1-i, light_y1-i), (light_x2+i, light_y2+i), color=(255, 90, 60, back_light), parent="cnv", rounding=35, thickness=2)

def show_card_open_animation(card_num):
    global open_gravity_direction, open_gravity, open_steps, copy_coords, showing_card, reserv_copy_coords

    light_x1 = card_coords[card_num][0][0]
    light_y1 = card_coords[card_num][0][1]

    light_x2 = card_coords[card_num][1][0]
    light_y2 = card_coords[card_num][1][1]

    if(len(copy_coords)==0):
        copy_coords = [reserv_copy_coords[card_num][0][0], reserv_copy_coords[card_num][0][1], reserv_copy_coords[card_num][1][0], reserv_copy_coords[card_num][1][1]]

    # 57 steps for opening

    steps = update_rect_physics(50, [light_x1, light_y1, light_x2, light_y2], [0.0, 0.0, 0.0, 0.0])

    card_coords[card_num][0][0] += steps[0]
    card_coords[card_num][0][1] += steps[1]

    card_coords[card_num][1][0] += steps[2]
    card_coords[card_num][1][1] += steps[3]

    dpg.draw_rectangle((card_coords[card_num][0][0], card_coords[card_num][0][1]), (card_coords[card_num][1][0], card_coords[card_num][1][1]), color=selected_theme["Card_Brdr"], fill=selected_theme["Card_Bgr"], parent="cnv", rounding=35, thickness=3)

    for i in range(50, 0, -1):
        back_light = cards_lightning[card_num]*(3/i/i)

        dpg.draw_rectangle((light_x1-i, light_y1-i), (light_x2+i, light_y2+i), color=(255, 90, 60, back_light), parent="cnv", rounding=35, thickness=3)

    if(sum(steps)==0 or showing_card):
        showing_card = 1
        show_card(card_num)

def show_card_close_animation(card_num):
    global open_gravity_direction, open_gravity, open_steps, copy_coords, card_open_animation, btn_back_light, btn_back_light_gravity
    global close_gravity_direction, close_gravity, close_steps, copy_coords, card_close_animation, mouse_on_close_btn, showing_card, card_slow_showing

    light_x1 = card_coords[card_num][0][0]
    light_y1 = card_coords[card_num][0][1]

    light_x2 = card_coords[card_num][1][0]
    light_y2 = card_coords[card_num][1][1]

    steps = update_rect_close_physics(copy_coords, [light_x1, light_y1, light_x2, light_y2], [0.0, 0.0, 0.0, 0.0])

    card_coords[card_num][0][0] += steps[0]
    card_coords[card_num][0][1] += steps[1]

    card_coords[card_num][1][0] += steps[2]
    card_coords[card_num][1][1] += steps[3]

    if(sum(steps)==0):
        card_open_animation = -1
        open_gravity_direction = -1
        open_gravity = 0
        open_steps = [0, 0, 0, 0]

        card_slow_showing = 255

        showing_card = 0

        card_close_animation = -1
        close_gravity_direction = -1
        close_gravity = 0
        close_steps = [0, 0, 0, 0]

        mouse_on_close_btn = 0

        btn_back_light=0
        btn_back_light_gravity=0

        copy_coords = []

def show_card(num):
    global mouse_on_close_btn, btn_back_light, btn_back_light_gravity, copy_coords, card_slow_showing, card_close_animation

    dpg.draw_rectangle((0, 0), (window_size[0], window_size[1]), fill=(selected_theme["Page_Bgr"][0]/2, selected_theme["Page_Bgr"][1]/2, selected_theme["Page_Bgr"][2]/2, (255-card_slow_showing)*0.5), parent="cnv")

    dpg.draw_rectangle((card_coords[card_open_animation-1][0][0], card_coords[card_open_animation-1][0][1]), (card_coords[card_open_animation-1][1][0], card_coords[card_open_animation-1][1][1]), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", rounding=35, thickness=3)
    dpg.draw_rectangle((window_size[0]-210, window_size[1]-130), (window_size[0]-80, window_size[1]-80), color=selected_theme['Card_Brdr'], fill=selected_theme['Card_Bgr'], parent="cnv", rounding=10, thickness=3)

    dpg.draw_text((window_size[0]-193, window_size[1]-118), "Закрыть", color=selected_theme["Main_Text" if(mouse_on_close_btn) else "Notmain_text"], size=22, parent="cnv", tag="close_btn_text")
    dpg.bind_item_font("close_btn_text", font1)

    if(mouse_on_close_btn and btn_back_light<255):
        btn_back_light += btn_back_light_gravity
        if(btn_back_light_gravity<40): btn_back_light_gravity += 1

    elif(btn_back_light>0):
        btn_back_light -= btn_back_light_gravity 

        if(btn_back_light_gravity>1): btn_back_light_gravity -= 1 

    for i in range(20, 0, -1):
        back_light = btn_back_light*(1/i/i)
    
        dpg.draw_rectangle((window_size[0]-210-i, window_size[1]-130-i), (window_size[0]-80+i, window_size[1]-80+i), color=(255, 90, 60, back_light), parent="cnv", rounding=10, thickness=3)

    # тут пропишем функции для отображения параметров

    if(num==1):
        statistic_card()
    elif(num==2):
        map_card()
    elif(num==3):
        history_card()
    elif(num==5):
        routers_card()
    elif(num==6):
        router_details_card()
    elif(num==7):
        recomendations_card()
    elif(num==4):
        notifications_card()
    elif(num==8):
        excel_card()

    if(card_slow_showing>0 and card_close_animation>-2): card_slow_showing -= 7
    elif(card_close_animation==-2 and card_slow_showing<255):
        card_slow_showing += 10
    elif(card_close_animation==-2):
        card_close_animation = card_open_animation

    dpg.draw_rectangle((card_coords[card_open_animation-1][0][0], card_coords[card_open_animation-1][0][1]), (card_coords[card_open_animation-1][1][0], card_coords[card_open_animation-1][1][1]), fill=(selected_theme["Card_Bgr"][0], selected_theme["Card_Bgr"][1], selected_theme["Card_Bgr"][2], card_slow_showing), color=selected_theme["Card_Brdr"], parent="cnv", rounding=35, thickness=3)

def draw_cards():
    global hist_table_params, change_theme, selected_theme, click, sound_enabled
    # Карта

    dpg.draw_text((card_coords[2][0][0]+20, card_coords[2][0][1]+20), "Карта", color=selected_theme["Notmain_text"], size=28, parent="cnv", tag="test_text")
    dpg.bind_item_font("test_text", font1)
    dpg.draw_image("rus_map", (card_coords[2][0][0]+10, card_coords[2][0][1]+10), (card_coords[2][0][0]+210, card_coords[2][0][1]+210), parent="cnv")

    map_statuses = get_states_count()
    
    dpg.draw_text((card_coords[2][0][0]+40, card_coords[2][0][1]+165), f"{map_statuses[2]} CRIT | {map_statuses[1]} MED | {map_statuses[0]} OK", color=selected_theme["Notmain_text"], size=14, parent="cnv", tag="test_text2")
    dpg.bind_item_font("test_text2", font1)

    color_param = max(map_statuses[0]//3-(map_statuses[2]//2), 0)
    color = (180*(color_param!=2), 180*(color_param!=0), 70)
    dpg.draw_ellipse((card_coords[2][0][0]+25, card_coords[2][0][1]+170), (card_coords[2][0][0]+30, card_coords[2][0][1]+175), fill=color, color=color, parent="cnv")

    # История

    dpg.draw_text((card_coords[3][0][0]+20, card_coords[3][0][1]+20), "История", color=selected_theme["Notmain_text"], size=28, parent="cnv", tag="test_text3")
    dpg.bind_item_font("test_text3", font1)
    dpg.draw_image("hist_icon", (card_coords[3][0][0]+110, card_coords[3][0][1]+65), (card_coords[3][0][0]+205, card_coords[3][0][1]+160), parent="cnv")

    dpg.draw_text((card_coords[3][0][0]+20, card_coords[3][0][1]+167), f"~{get_notifications_per_hour()} сообщений в час", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text4")
    dpg.bind_item_font("test_text4", font1)

    dpg.draw_text((card_coords[3][0][0]+30, card_coords[3][0][1]+90), len(hist_table_params), color=selected_theme["Notmain_text"], size=50, parent="cnv", tag="test_text444")
    dpg.bind_item_font("test_text444", font1)

    dpg.draw_text((card_coords[3][0][0]+20, card_coords[3][0][1]+55), "журнал событий", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text44")
    dpg.bind_item_font("test_text44", font1)

    # Уведомления

    dpg.draw_text((card_coords[4][0][0]+20, card_coords[4][0][1]+20), "Уведомления", color=selected_theme["Notmain_text"], size=24, parent="cnv", tag="test_text5")
    dpg.bind_item_font("test_text5", font1)
    dpg.draw_image("noti_icon", (card_coords[4][0][0]+100, card_coords[4][0][1]+55), (card_coords[4][0][0]+195, card_coords[4][0][1]+150), parent="cnv")

    t_time = get_minutes_since_last_notification()
    if(t_time!=-1):
        dpg.draw_text((card_coords[4][0][0]+40, card_coords[4][0][1]+164), f"не смотрели {t_time} мин", color=selected_theme["Notmain_text"], size=14, parent="cnv", tag="test_text6")
        dpg.bind_item_font("test_text6", font1)

        dpg.draw_ellipse((card_coords[4][0][0]+25, card_coords[4][0][1]+170), (card_coords[4][0][0]+30, card_coords[4][0][1]+175), fill=selected_theme["Notmain_text"], color=selected_theme["Notmain_text"], parent="cnv")
    
    dpg.draw_ellipse((card_coords[4][0][0]+25, card_coords[4][0][1]+110), (card_coords[4][0][0]+35, card_coords[4][0][1]+120), fill=(220, 20, 30), color=(220, 20, 30), parent="cnv")
    dpg.draw_text((card_coords[4][0][0]+45, card_coords[4][0][1]+90), len(noti_table_params), color=selected_theme["Main_Text"], size=50, parent="cnv", tag="test_text66")
    dpg.bind_item_font("test_text66", font1)

    dpg.draw_text((card_coords[4][0][0]+20, card_coords[4][0][1]+50), "и проблемы", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text55")
    dpg.bind_item_font("test_text55", font1)

    # Статистика

    dpg.draw_text((card_coords[1][0][0]+20, card_coords[1][0][1]+20), "Статистика", color=selected_theme["Notmain_text"], size=24, parent="cnv", tag="test_text7")
    dpg.bind_item_font("test_text7", font1)
    dpg.draw_image("stat_icon", (card_coords[1][0][0]+100, card_coords[1][0][1]+55), (card_coords[1][0][0]+195, card_coords[1][0][1]+150), parent="cnv")

    dpg.draw_text((card_coords[1][0][0]+20, card_coords[1][0][1]+50), "по районам", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text77")
    dpg.bind_item_font("test_text77", font1)

    arrow, perc = get_stats_trend()

    dpg.draw_text((card_coords[1][0][0]+40, card_coords[1][0][1]+164), f"проблем {["больше", "меньше"][arrow]}", color=selected_theme["Notmain_text"], size=14, parent="cnv", tag="test_text8")
    dpg.bind_item_font("test_text8", font1)

    draw_arrow((card_coords[1][0][0]+30, card_coords[1][0][1]+97+22*arrow), (card_coords[1][0][0]+30, card_coords[1][0][1]+119-22*arrow), 55, parent="cnv", color=(40+130*(not arrow), 170-130*(not arrow), 60))

    dpg.draw_text((card_coords[1][0][0]+48, card_coords[1][0][1]+95), f"{perc}%", color=selected_theme["Notmain_text"], size=24, parent="cnv", tag="test_text88")
    dpg.bind_item_font("test_text88", font1)

    dpg.draw_ellipse((card_coords[1][0][0]+25, card_coords[1][0][1]+170), (card_coords[1][0][0]+30, card_coords[1][0][1]+175), fill=selected_theme["Notmain_text"], color=selected_theme["Notmain_text"], parent="cnv")

    # Список роутеров

    dpg.draw_text((card_coords[5][0][0]+20, card_coords[5][0][1]+20), "Роутеры", color=selected_theme["Notmain_text"], size=28, parent="cnv", tag="test_text9")
    dpg.bind_item_font("test_text9", font1)
    dpg.draw_image("rout_icon", (card_coords[5][0][0]+100, card_coords[5][0][1]+70), (card_coords[5][0][0]+200, card_coords[5][0][1]+165), parent="cnv")

    dpg.draw_text((card_coords[5][0][0]+20, card_coords[5][0][1]+55), "состояние узлов", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text99")
    dpg.bind_item_font("test_text99", font1)

    dpg.draw_text((card_coords[5][0][0]+40, card_coords[5][0][1]+170), "10/10 онлайн", color=selected_theme["Notmain_text"], size=14, parent="cnv", tag="test_text10")
    dpg.bind_item_font("test_text10", font1)

    rtr_speed = get_network_speeds()

    dpg.draw_text((card_coords[5][0][0]+20, card_coords[5][0][1]+95), f"↑{int(rtr_speed[1])} MB/s\n\n↓{int(rtr_speed[0])} MB/s", color=selected_theme["Notmain_text"], size=16, parent="cnv", tag="test_text100")
    dpg.bind_item_font("test_text100", font1)

    dpg.draw_ellipse((card_coords[5][0][0]+25, card_coords[5][0][1]+175), (card_coords[5][0][0]+30, card_coords[5][0][1]+180), fill=(0, 255, 50), color=(0, 255, 50), parent="cnv")

    # Подробнее о роутере

    dpg.draw_text((card_coords[6][0][0]+20, card_coords[6][0][1]+20), "Подробнее", color=selected_theme["Notmain_text"], size=28, parent="cnv", tag="test_text11")
    dpg.bind_item_font("test_text11", font1)
    dpg.draw_image("info_icon", (card_coords[6][0][0]+90, card_coords[6][0][1]+55), (card_coords[6][0][0]+195, card_coords[6][0][1]+150), parent="cnv")

    dpg.draw_text((card_coords[6][0][0]+20, card_coords[6][0][1]+55), "роутер №3", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text111")
    dpg.bind_item_font("test_text111", font1)

    dpg.draw_text((card_coords[6][0][0]+40, card_coords[6][0][1]+164), "показатели в норме", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text12")
    dpg.bind_item_font("test_text12", font1)

    dpg.draw_ellipse((card_coords[6][0][0]+25, card_coords[6][0][1]+170), (card_coords[6][0][0]+30, card_coords[6][0][1]+175), fill=selected_theme["Dark_text"], color=selected_theme["Dark_text"], parent="cnv")

    # Рекомендации

    dpg.draw_text((card_coords[7][0][0]+20, card_coords[7][0][1]+20), "Рекомендации", color=selected_theme["Notmain_text"], size=24, parent="cnv", tag="test_text13")
    dpg.bind_item_font("test_text13", font1)
    dpg.draw_image("reco_icon", (card_coords[7][0][0]+100, card_coords[7][0][1]+55), (card_coords[7][0][0]+200, card_coords[7][0][1]+150), parent="cnv")

    dpg.draw_text((card_coords[7][0][0]+20, card_coords[7][0][1]+50), "оператору", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text133")
    dpg.bind_item_font("test_text133", font1)

    all_recom = get_recommendations_count()

    dpg.draw_text((card_coords[7][0][0]+40, card_coords[7][0][1]+165), f"{all_recom[0]} важных | {all_recom[1]} всего", color=selected_theme["Notmain_text"], size=14, parent="cnv", tag="test_text14")
    dpg.bind_item_font("test_text14", font1)

    dpg.draw_ellipse((card_coords[7][0][0]+25, card_coords[7][0][1]+170), (card_coords[7][0][0]+30, card_coords[7][0][1]+175), fill=(255, 0, 50), color=(255, 0, 50), parent="cnv")

    # Отчет

    dpg.draw_text((card_coords[8][0][0]+20, card_coords[8][0][1]+20), "Выгрузить данные", color=selected_theme["Notmain_text"], size=20, parent="cnv", tag="test_text15")
    dpg.bind_item_font("test_text15", font1)
    dpg.draw_image("excl_icon", (card_coords[8][0][0]+100, card_coords[8][0][1]+55), (card_coords[8][0][0]+195, card_coords[8][0][1]+150), parent="cnv")

    dpg.draw_text((card_coords[8][0][0]+30, card_coords[8][0][1]+165), "используя формат .xls", color=selected_theme["Dark_text"], size=14, parent="cnv", tag="test_text16")
    dpg.bind_item_font("test_text16", font1)

    draw_arrow((card_coords[8][0][0]+30, card_coords[8][0][1]+105), (card_coords[8][0][0]+90, card_coords[8][0][1]+105), 150, parent="cnv", color=selected_theme["Card_Brdr"])

    # Главная карточка

    dpg.draw_line((card_coords[0][0][0]+50, card_coords[0][0][1]+25), (card_coords[0][0][0]+50, card_coords[0][0][1]+155), thickness=2, color=selected_theme["Card_Brdr"], parent="cnv")
    dpg.draw_line((card_coords[0][0][0]+50, card_coords[0][0][1]+155), (card_coords[0][0][0]+180, card_coords[0][0][1]+155), thickness=2, color=selected_theme["Card_Brdr"], parent="cnv")

    for k in range(3):
        dpg.draw_text((card_coords[0][0][0]+33-16*(k==0), card_coords[0][0][1]+38+40*k), ">"*(k==0)+f"{[10, 7, 3][k]}", color=selected_theme["Dark_text"], size=14, parent="cnv", tag=f"test_text17{k}")
        dpg.bind_item_font(f"test_text17{k}", font1)
        for i in range(9):
            dpg.draw_line((card_coords[0][0][0]+50+15*i, card_coords[0][0][1]+45+40*k), (card_coords[0][0][0]+58+15*i, card_coords[0][0][1]+45+40*k), thickness=1, color=selected_theme["Card_Brdr"], parent="cnv")

    statuses = get_states_count()
    change_theme = 0

    for k in range(3):
        dpg.draw_text((card_coords[0][0][0]+56+42*k+6*(k==2), card_coords[0][0][1]+160), ["CRIT", "MED", "OK"][k], color=selected_theme["Dark_text"], size=14, parent="cnv", tag=f"test_text177{k}")
        dpg.bind_item_font(f"test_text177{k}", font1)

        dpg.draw_rectangle((card_coords[0][0][0]+65+42*k, card_coords[0][0][1]+45+11*(10-min(statuses[2-k], 10))), (card_coords[0][0][0]+80+42*k, card_coords[0][0][1]+155), fill=(180*(k!=2), 180*(k!=0), 70), color=selected_theme["Card_Brdr"], parent="cnv", rounding=3, thickness=2)

    # значки Сменить тему, без звука, обновить

    for k in range(3):
        if((card_coords[0][0][0]+215+80*k<mouseCoords[0]<card_coords[0][0][0]+275+80*k) and (card_coords[0][0][1]+50<mouseCoords[1]<card_coords[0][0][1]+110)):
            dpg.draw_rectangle((card_coords[0][0][0]+215+80*k, card_coords[0][0][1]+50), (card_coords[0][0][0]+275+80*k, card_coords[0][0][1]+110), fill=(50, 50, 50, 50), color=selected_theme["Card_Brdr"], parent="cnv", rounding=17, thickness=3)
            if(click and k==2):
                if(selected_theme==dark_theme): selected_theme = light_theme
                else: selected_theme = dark_theme
                click = 0
            if(click and k==1):
                force_update()
                click = 0
            if(click and k==0):
                sound_enabled = not sound_enabled
                click = 0
        
        else: dpg.draw_rectangle((card_coords[0][0][0]+215+80*k, card_coords[0][0][1]+50), (card_coords[0][0][0]+275+80*k, card_coords[0][0][1]+110), fill=selected_theme["Page_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", rounding=17, thickness=3)
        
        if(k==0): dpg.draw_image(f"btn_icon{1+3*sound_enabled}.png", (card_coords[0][0][0]+220+80*k, card_coords[0][0][1]+55), (card_coords[0][0][0]+270+80*k, card_coords[0][0][1]+105), parent="cnv")
        else: dpg.draw_image(f"btn_icon{k+1}.png", (card_coords[0][0][0]+220+80*k, card_coords[0][0][1]+55), (card_coords[0][0][0]+270+80*k, card_coords[0][0][1]+105), parent="cnv")

    dpg.draw_text((card_coords[0][0][0]+210, card_coords[0][0][1]+130), get_last_measurement_datetime(), color=selected_theme["Card_Brdr"], size=28, parent="cnv", tag="test_text19")
    dpg.bind_item_font("test_text19", font1)

def update_interface():
    global card_coords, change_theme, reserv_copy_coords, intro_play, noti_table_params, hist_table_params

    table_params1 = build_notifications()
    noti_table_params = []
    hist_table_params = []

    for i in range(len(table_params1)):
        if(i not in completed_notification):
            noti_table_params.append(table_params1[i])
        if(i in completed_notification):
            hist_table_params.append(table_params1[i])

    dpg.delete_item("cnv", children_only=True)

    tick_update()

    back_light = 150
    #dpg.draw_rectangle((0, 0), (window_size[0], window_size[1]), fill=selected_theme["Page_Bgr"], parent="cnv", multicolor=True, corner_colors=[(255, 214, 0, back_light), (255, 160, 0, back_light), (190, 20, 130, back_light), (220, 40, 90, back_light)])
    if(selected_theme==dark_theme): dpg.draw_rectangle((0, 0), (window_size[0], window_size[1]), fill=selected_theme["Page_Bgr"], parent="cnv", multicolor=True, corner_colors=[(24, 18, 14), (16, 18, 24), (16, 18, 24), (16, 18, 24)])
    else: dpg.draw_rectangle((0, 0), (window_size[0], window_size[1]), fill=selected_theme["Page_Bgr"], parent="cnv", multicolor=True, corner_colors=[(255, 237, 205), (246, 247, 249), (246, 247, 249), (246, 247, 249)])

    card_size_x = window_size[0]//4.5
    card_size_y = window_size[1]//3.5

    for i in range(3):
        for j in range(4):
            ind = i*4+j-3
            card_x = (window_size[0]//4-card_size_x)/2+(window_size[0]//4)*j
            card_y = (window_size[0]//4-card_size_x)/2+(window_size[0]//4-card_size_x)/2+(card_size_y+25)*i
                
            if(i==0 and j!=2): continue

            if(i==0 and j==2):
                card_next_x = (window_size[0]//4-card_size_x)/2+(window_size[0]//4)*(j+1)
       
                if(len(card_coords)<10):
                    card_coords.append([[card_x, card_y], [card_next_x+card_size_x, card_y+card_size_y]])
                    reserv_copy_coords.append([[card_x, card_y], [card_next_x+card_size_x, card_y+card_size_y]])

                dpg.draw_rectangle((card_coords[ind][0][0], card_coords[ind][0][1]), (card_coords[ind][1][0], card_coords[ind][1][1]), color=selected_theme["Card_Brdr"], fill=selected_theme["Card_Bgr"], parent="cnv", rounding=35, thickness=3)
                
                if(mouse_on_card==2+1):
                    pass # написать анимацию при наведении на кнопку

            else:
                # вставим блок управления подсветкой
                if(len(card_coords)>=10 and mouse_on_card==ind+1 and cards_lightning[ind]<255 and card_open_animation==-1):
                    cards_lightning[ind] += cards_lightning_gravity[ind]
                    card_coords[ind][0][1] -= cards_lightning_gravity[ind]*0.06
                    card_coords[ind][1][1] -= cards_lightning_gravity[ind]*0.06
                    if(cards_lightning_gravity[ind]<40): cards_lightning_gravity[ind] += 1

                elif(cards_lightning[ind]>0 and mouse_on_card!=ind+1):
                    cards_lightning[ind] -= cards_lightning_gravity[ind] 
                    card_coords[ind][0][1] += cards_lightning_gravity[ind]*0.06
                    card_coords[ind][1][1] += cards_lightning_gravity[ind]*0.06

                    if(cards_lightning_gravity[ind]>1): cards_lightning_gravity[ind] -= 1 

                if(len(card_coords)<10):
                    card_coords.append([[card_x, card_y], [card_x+card_size_x, card_y+card_size_y]])
                    reserv_copy_coords.append([[card_x, card_y], [card_x+card_size_x, card_y+card_size_y]])
                dpg.draw_rectangle((card_coords[ind][0][0], card_coords[ind][0][1]), (card_coords[ind][1][0], card_coords[ind][1][1]), color=(255, 90, 60) if(mouse_on_card==i*4+j-2 and card_open_animation==-1) else selected_theme["Card_Brdr"], fill=selected_theme["Card_Bgr"], parent="cnv", rounding=35, thickness=3)

                animate_card_light(ind)

    dpg.draw_image("logo", (180, 35), (220, 75), parent="cnv")

    draw_cards()

    dpg.draw_text((30, 40), "Ваше лого", color=selected_theme["Main_Text"], size=26, parent="cnv", tag="title_text")
    dpg.bind_item_font("title_text", font1)

    if(change_theme):
        dpg.draw_text((240, 45), "нажмите, чтобы сменить тему", color=selected_theme["Dark_text"], size=16, parent="cnv", tag="theme_text")
        dpg.bind_item_font("theme_text", font2)

    dpg.draw_text((30, 85), "Мониторинг качества | <Город> и <Округ>", color=selected_theme["Notmain_text"], size=20, parent="cnv", tag="subtitle_text")
    dpg.bind_item_font("subtitle_text", font2)

    if(card_open_animation>0):
        if(card_close_animation<0): show_card_open_animation(card_open_animation-1)
        else: show_card_close_animation(card_close_animation-1)

    if(intro_play==1):
        if(play_intro_animation(font1)==0):
            intro_play = 1

def _init_pygame_audio():
    if _pygame_ready[0]:
        return True
    try:
        pygame.mixer.init()
        _pygame_ready[0] = True
        return True
    except Exception:
        return False

def check_new_notifications():
    """Каждый кадр: если появилось новое уведомление — проигрывает noti_sound.mp3."""
    notifications = build_notifications()
    current_ids = {n["id"] for n in notifications}

    if _known_notif_ids[0]:
        if current_ids - _known_notif_ids[0]:
            if(sound_enabled):
                try:
                    if _init_pygame_audio():
                        if _noti_sound[0] is None:
                            _noti_sound[0] = pygame.mixer.Sound(resource_path("noti_sound.mp3"))
                        _noti_sound[0].play()
                except Exception:
                    pass

    _known_notif_ids[0] = current_ids

def draw_arrow(p1, p2, square_size, color=(255, 255, 255, 255), parent=None):
    """
    Стрелка от p1 к p2, пропорциональная квадрату со стороной square_size.
    Наконечник — две отдельные скруглённые палочки.
    """
    x1, y1 = p1
    x2, y2 = p2

    # пропорции от размера квадрата
    thickness = max(1.0, square_size * 0.06)     # толщина всех палочек
    head_len = square_size * 0.2                # длина крыла наконечника
    angle_spread = math.radians(40)              # половина угла раскрытия

    # направление
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length == 0:
        return
    ux, uy = dx / length, dy / length

    # линия до острия (не до основания — крылья сами сформируют остриё)
    dpg.draw_line((x1, y1), (x2, y2), color=color,
                  thickness=thickness, parent=parent)

    # два крыла: от острия назад под углом к оси
    base_angle = math.atan2(uy, ux)
    for sign in (-1, 1):
        wing_angle = base_angle + math.pi + sign * angle_spread
        wx = x2 + head_len * math.cos(wing_angle)
        wy = y2 + head_len * math.sin(wing_angle)
        dpg.draw_line((x2, y2), (wx, wy), color=color,
                      thickness=thickness, parent=parent)

    # скругление концов: маленькие круги на острие, на концах крыльев и в начале
    r = thickness * 0.5
    dpg.draw_circle((x2+0.5, y2), r, color=color, fill=color, parent=parent)
    dpg.draw_circle((x1+0.5, y1), r, color=color, fill=color, parent=parent)
    for sign in (-1, 1):
        wing_angle = base_angle + math.pi + sign * angle_spread
        wx = x2 + head_len * math.cos(wing_angle)
        wy = y2 + head_len * math.sin(wing_angle)
        dpg.draw_circle((wx+0.5, wy), r, color=color, fill=color, parent=parent)

def catmull_rom(points, samples_per_seg=20):
    """Возвращает сглаженный список точек через Catmull-Rom."""
    if len(points) < 2:
        return points
    # дублируем крайние точки для крайних сегментов
    pts = [points[0]] + list(points) + [points[-1]]
    result = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i-1], pts[i], pts[i+1], pts[i+2]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2, t3 = t*t, t*t*t
            x = 0.5 * ((2*p1[0]) +
                       (-p0[0] + p2[0]) * t +
                       (2*p0[0] - 5*p1[0] + 4*p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3*p1[0] - 3*p2[0] + p3[0]) * t3)
            y = 0.5 * ((2*p1[1]) +
                       (-p0[1] + p2[1]) * t +
                       (2*p0[1] - 5*p1[1] + 4*p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3*p1[1] - 3*p2[1] + p3[1]) * t3)
            result.append((x, y))
    result.append(points[-1])
    return result

def draw_smooth_line(points, samples_per_seg=20, color=(255,255,255,255), thickness=2, parent=None):
    smooth = catmull_rom(points, samples_per_seg)
    for i in range(len(smooth) - 1):
        dpg.draw_line(smooth[i], smooth[i+1], color=color, thickness=thickness, parent=parent)

def statistic_card():
    dpg.draw_text((80, 80), "Статистика по сети", size=30, color=selected_theme["Main_Text"], parent="cnv", tag="statistic_text1")
    dpg.bind_item_font("statistic_text1", font1)

    for i in range(0, 10, 1):
        dpg.draw_text((90+10*(i!=0), 150+13*3*i), f"{10-i}", size=18, color=selected_theme["Dark_text"], parent="cnv", tag=f"statistic_text2{i}")
        dpg.bind_item_font(f"statistic_text2{i}", font1)

    rtr_states = get_routers_statuses_intime()
    graphic_time = list(rtr_states.keys())

    for i, time in zip(range(0, len(graphic_time)-5, 5), graphic_time[: : (len(graphic_time)+5)//5]):
        dpg.draw_text((135+15*i, 560), time, size=18, color=selected_theme["Dark_text"], parent="cnv", tag=f"statistic_text3{i}")
        dpg.bind_item_font(f"statistic_text3{i}", font1)

    #dpg.draw_rectangle((100, 100), (400, 400), fill=(244, 0, 0), parent="cnv")
    points = [[], [], []]

    for crd, i in zip(list(rtr_states.values()), range(len(graphic_time))):
        points[2].append([120+i*13, 550-(crd[0])*39])
        points[1].append([120+i*13, 550-(crd[1])*39])
        points[0].append([120+i*13, 550-(crd[2])*39])

    dpg.draw_polygon(points[0], parent="cnv", color=(180, 0, 70), thickness=2)
    dpg.draw_polygon(points[1], parent="cnv", color=(180, 180, 70), thickness=2)
    dpg.draw_polygon(points[2], parent="cnv", color=(0, 180, 70), thickness=2)

    dpg.draw_line((120, 140), (120, 550), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)
    dpg.draw_line((120, 550), (500, 550), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)

    dpg.draw_line((523, 80), (523, 620), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)

    district_percent_problems = get_percent_by_raion()
    district_names = list(district_percent_problems.keys())
    district_percents = list(district_percent_problems.values())

    dpg.draw_text((550, 80), "Районы по % проблем", size=30, color=selected_theme["Notmain_text"], parent="cnv", tag=f"statistic_text5")
    dpg.bind_item_font(f"statistic_text5", font1)

    plotnost = 50

    for i in range(len(district_percent_problems)):
        dpg.draw_text((550, 130+plotnost*i), district_names[i], size=18, color=selected_theme["Notmain_text"], parent="cnv", tag=f"statistic_text4{i}")
        dpg.bind_item_font(f"statistic_text4{i}", font1)

        if(district_percents[i]<10): perc_color = 0
        elif(district_percents[i]<50): perc_color = 1
        else: perc_color = 2

        dpg.draw_rectangle((550, 160+plotnost*i), (850, 170+plotnost*i), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3, rounding=4)
        dpg.draw_rectangle((552, 162+plotnost*i), (552+2.96*district_percents[i], 168+plotnost*i), fill=(180*(perc_color!=0), 180*(perc_color!=2), 70), color=(0, 0, 0, 0), parent="cnv", thickness=1, rounding=10)

        dpg.draw_text((865, 157+plotnost*i), str(district_percents[i])+"%", size=16, color=selected_theme["Notmain_text"], parent="cnv", tag=f"statistic_text44{i}")
        dpg.bind_item_font(f"statistic_text44{i}", font1)

    routers_speed, speed_percent_speeds, perc_colors = get_routers_speed()
    speed_names = ["Пинг мс", "Загрузка МБ/с", "Выгрузка МБ/с", "Потеря данных %", "Задержка мс"]
    speed_speeds = list(routers_speed.values())

    for i in range(len(routers_speed)):
        dpg.draw_text((550, 420+plotnost/1.8*i), speed_names[i], size=18, color=selected_theme["Dark_text"], parent="cnv", tag=f"statistic_text7{i}")
        dpg.bind_item_font(f"statistic_text7{i}", font1)

        perc_color = perc_colors[i]

        dpg.draw_rectangle((740, 424+plotnost/1.8*i), (850, 434+plotnost/1.8*i), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3, rounding=4)
        dpg.draw_rectangle((742, 426+plotnost/1.8*i), (742+1.46*speed_percent_speeds[i], 432+plotnost/1.8*i), fill=(180*(perc_color!=0), 180*(perc_color!=2), 70), color=(0, 0, 0, 0), parent="cnv", thickness=1, rounding=10)

        dpg.draw_text((865, 420+plotnost/1.8*i), speed_speeds[i], size=16, color=selected_theme["Dark_text"], parent="cnv", tag=f"statistic_text77{i}")
        dpg.bind_item_font(f"statistic_text77{i}", font1)

def routers_card():
    global routers_scroll_coord, now_routers

    dpg.draw_text((80, 80), "Мониторинг устройств", size=30, color=selected_theme["Main_Text"], parent="cnv", tag="routers_text1")
    dpg.bind_item_font("routers_text1", font1)

    dpg.draw_text((80, 135), "Фильтры:", size=24, color=selected_theme["Notmain_text"], parent="cnv", tag="routers_text2")
    dpg.bind_item_font("routers_text2", font1)

    dpg.draw_rectangle((80, 180), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", rounding=35, thickness=3)
    dpg.draw_rectangle((80, 400), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)

    dpg.draw_rectangle((82, 300), (918, 548), fill=selected_theme["Card_Bgr"], color=(0, 0, 0, 0), parent="cnv")

    dpg.draw_line((80, 230), (920, 230), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)

    dpg.draw_line((160, 180), (160, 550), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)
    dpg.draw_line((380, 180), (380, 550), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)
    dpg.draw_line((530, 180), (530, 550), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)

    for i in range(1, 6): dpg.draw_line((530+i*60, 180), (530+i*60, 550), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)

    now_routers = get_now_routers(filts_states[0])

    paddings = [80, 220, 150, 55, 60, 63, 65, 70]
    sizes = [14, 14, 13, 16, 16, 16, 16, 16, 14]

    table_titles = ["ID", "Адрес", "Район", "Ping", "Down", "Up-ld", "Loss", "Jitter", "Статус"]

    for j in range(9):
        dpg.draw_text((92+sum(paddings[0: j])+20*(j==0)+70*(j==1)+40*(j==2)-10*(j==8)-5*(j==7), 200), table_titles[j], size=16, color=selected_theme["Notmain_text"], parent="cnv", tag=f"routers_text4{j}")
        dpg.bind_item_font(f"routers_text4{j}", font1)

    new_now_routers = []
    for i in range(len(now_routers)):
        router_params = now_routers[i]

        if(filts_states[2]!=0 and filts_states[2]!="Статус" and router_params[-1]!=filts_states[2]): continue
        if(filts_states[1]!=0 and filts_states[1]!="Адрес" and router_params[1]!=filts_states[1]): continue

        new_now_routers.append(now_routers[i])

    now_routers = new_now_routers

    for i in range(len(now_routers)):
        router_params = now_routers[i]

        for j in range(len(router_params)):
            if(180+67+50*i-routers_scroll_coord<230 or 180+67+50*i-routers_scroll_coord>515): break
            dpg.draw_text((92+sum(paddings[0: j]), 180+67+50*i-routers_scroll_coord), router_params[j], size=sizes[j], color=selected_theme["Notmain_text"], parent="cnv", tag=f"routers_text3{i}{j}")
            dpg.bind_item_font(f"routers_text3{i}{j}", font1)

            dpg.draw_line((80, 210+70+50*i-routers_scroll_coord), (920, 210+70+50*i-routers_scroll_coord), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)

            if(j==len(router_params)-1):
                k = 2-["OK", "MEDIUM", "CRITICAL"].index(router_params[j])
                dpg.draw_ellipse((77+sum(paddings[0: j]), 180+69+50*i-routers_scroll_coord), (87+sum(paddings[0: j]), 180+79+50*i-routers_scroll_coord), fill=(180*(k!=2), 180*(k!=0), 70), color=(0, 0, 0, 0), parent="cnv")

    dpg.draw_text((80, 585), '*для дополнительной информации перейдите в раздел "Подробнее"', size=18, color=selected_theme["Dark_text"], parent="cnv", tag="routers_text5")
    dpg.bind_item_font("routers_text5", font1)

    #create_fall_list(150, 135, 200, "period", ("a", "b", "c"))
    dpg.configure_item("period", show=card_close_animation!=-2)
    dpg.configure_item("period_wnd", show=card_close_animation!=-2)

    dpg.configure_item("adress", show=card_close_animation!=-2)
    dpg.configure_item("adress_wnd", show=card_close_animation!=-2)

    dpg.configure_item("status", show=card_close_animation!=-2)
    dpg.configure_item("status_wnd", show=card_close_animation!=-2)

    dpg.configure_item("btn1", show=card_close_animation!=-2)
    dpg.configure_item("btn1_wnd", show=card_close_animation!=-2)

def create_fall_list(pos_x, pos_y, size, name, vars, another_font=0, height=26):
    with dpg.child_window(pos=(pos_x, pos_y), width=size, height=height, no_scrollbar=True, border=False, show=False, tag=f"{name}_wnd"):
        dpg.add_combo(vars, label="", width=size, default_value=vars[0], tag=name, show=False, callback=on_select)
        if(another_font==0): dpg.bind_item_font(name, font3)
        elif(another_font==1): dpg.bind_item_font(name, font4)
        elif(another_font==2): dpg.bind_item_font(name, font5)

def create_btn(pos_x, pos_y, size, text, name):
    with dpg.child_window(pos=(pos_x, pos_y), width=size, height=26, no_scrollbar=True, border=False, show=False, tag=f"{name}_wnd"):
        dpg.add_button(label=text, width=size, tag=name, enabled=True, show=False, callback=on_click1)
        dpg.bind_item_font(name, font3)

def router_details_card():
    dpg.draw_text((80, 80), "Информация по роутеру: ", size=22, color=selected_theme["Main_Text"], parent="cnv", tag="details_text1")
    dpg.bind_item_font("details_text1", font1)

    dpg.configure_item("router_list", show=card_close_animation!=-2)
    dpg.configure_item("router_list_wnd", show=card_close_animation!=-2)

    dpg.configure_item("metric", show=card_close_animation!=-2)
    dpg.configure_item("metric_wnd", show=card_close_animation!=-2)

    router_name = dpg.get_value("router_list")
    details_params = get_details_for_router(router_name)

    dpg.draw_text((80, 110), f"{details_params[0]} • {details_params[1]} • за 30 минут", size=16, color=selected_theme["Notmain_text"], parent="cnv", tag="details_text2")
    dpg.bind_item_font("details_text2", font1)

    # карточка графика

    k = ["OK", "MEDIUM", "CRITICAL"].index(details_params[2])

    dpg.draw_ellipse((605, 82), (630, 107), fill=(200*(k!=0), 200*(k!=2), 70), color=(200*(k!=0), 200*(k!=2), 70, 100), parent="cnv", thickness=5)

    dpg.draw_text((640, 80), details_params[2], size=30, color=selected_theme["Main_Text"], parent="cnv", tag="details_text3")
    dpg.bind_item_font("details_text3", font1)

    dpg.draw_rectangle((80, 150), (600, 350), color=selected_theme["Card_Brdr"], fill=selected_theme["Card_Bgr"], parent="cnv", rounding=35, thickness=3)
    
    dpg.draw_rectangle((630, 150), (920, 350), color=selected_theme["Card_Brdr"], fill=selected_theme["Card_Bgr"], parent="cnv", rounding=35, thickness=3)
    dpg.draw_rectangle((630, 380), (920, 550), color=selected_theme["Card_Brdr"], fill=selected_theme["Card_Bgr"], parent="cnv", rounding=35, thickness=3)
    
    dpg.draw_rectangle((80, 380), (600, 550), color=selected_theme["Card_Brdr"], fill=selected_theme["Card_Bgr"], parent="cnv", rounding=35, thickness=3)

    grap_x, grap_y = 120, 200

    rtr_states = get_metric_states(router_name, dpg.get_value("metric"))
    graphic_time = list(get_routers_statuses_intime().keys())

    for i, time in zip(range(0, len(graphic_time), 5), graphic_time[: : (len(graphic_time)+5)//5]):
        dpg.draw_text((grap_x+45+15*i, grap_y+120), time, size=18, color=selected_theme["Dark_text"], parent="cnv", tag=f"details_text4{i}")
        dpg.bind_item_font(f"details_text4{i}", font1)

    for i in range(0, 12, 2):
        dpg.draw_text((grap_x-22, grap_y+10*i), f"{((max(rtr_states)/10))*(12-i):.1f}", size=18, color=selected_theme["Dark_text"], parent="cnv", tag=f"statistic_text2{i}")
        dpg.bind_item_font(f"statistic_text2{i}", font1)

    #dpg.draw_rectangle((100, 100), (400, 400), fill=(244, 0, 0), parent="cnv")
    points = [[], []]

    average = moving_average_5(rtr_states)
    for i in range(len(rtr_states)):
        points[1].append([grap_x+30+i*13, grap_y+110-(average[i]*(80/max(rtr_states)))])
        points[0].append([grap_x+30+i*13, grap_y+110-(rtr_states[i]*(80/max(rtr_states)))])

    dpg.draw_polygon(points[0], parent="cnv", color=selected_theme["Dark_text"], thickness=2)
    dpg.draw_polygon(points[1], parent="cnv", color=(220, 120, 90), thickness=2)

    dpg.draw_line((grap_x+30, grap_y), (grap_x+30, grap_y+110), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)
    dpg.draw_line((grap_x+30, grap_y+110), (grap_x+407, grap_y+110), color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)

    dpg.draw_text((120, 165), "Динамика показателя", size=18, color=selected_theme["Notmain_text"], parent="cnv", tag="details_text5")
    dpg.bind_item_font("details_text5", font1)

    # Средние за период

    dpg.draw_text((650, 165), "Статистика за период", size=18, color=selected_theme["Notmain_text"], parent="cnv", tag="details_text6")
    dpg.bind_item_font("details_text6", font1)

    average_period_params = get_details_params(router_name)

    for i in range(5):
        dpg.draw_text((650, 215+23*i), ["ping", "down", "up", "loss", "jitter"][i], size=18, color=selected_theme["Dark_text"], parent="cnv", tag=f"details_text6{i}")
        dpg.bind_item_font(f"details_text6{i}", font1)

        for j in range(3):
            if(i==0):
                dpg.draw_text((725+62*j, 190), ["сред.", "мин", "макс"][j], size=18, color=selected_theme["Dark_text"], parent="cnv", tag=f"details_text6{i}{j}")
                dpg.bind_item_font(f"details_text6{i}{j}", font1)

            dpg.draw_text((725+62*j, 215+23*i), average_period_params[j][i], size=18, color=selected_theme["Notmain_text"], parent="cnv", tag=f"details_text7{i}{j}")
            dpg.bind_item_font(f"details_text7{i}{j}", font1)

    # Текущие показатели

    dpg.draw_text((650, 130+265), "Текущие показатели", size=18, color=selected_theme["Notmain_text"], parent="cnv", tag="details_text8")
    dpg.bind_item_font("details_text8", font1)

    average_period_params = get_now_details_params(router_name)

    for i in range(5):
        dpg.draw_text((650, 230+215+23*i-23), ["ping", "down", "up", "loss", "jitter"][i], size=18, color=selected_theme["Dark_text"], parent="cnv", tag=f"details_text8{i}")
        dpg.bind_item_font(f"details_text8{i}", font1)

        dpg.draw_text((755, 230+215+23*i-23), str(average_period_params[i])+" "+["мс", "Мбит/с", "Мбит/с", "%", "мс"][i], size=18, color=selected_theme["Notmain_text"], parent="cnv", tag=f"details_text10{i}{j}")
        dpg.bind_item_font(f"details_text10{i}{j}", font1)

    # рекомендации

    dpg.draw_text((120, 130+265), "Рекомендации", size=24, color=selected_theme["Main_Text"], parent="cnv", tag="details_text11")
    dpg.bind_item_font("details_text11", font1)

    dpg.draw_text((120, 160+275), wrap_sentence(diagnose(router_name), 40), size=20, color=selected_theme["Notmain_text"], parent="cnv", tag="details_text12")
    dpg.bind_item_font("details_text12", font1)

    dpg.draw_text((120, 300+265), "Длительность в состояниях", size=24, color=selected_theme["Notmain_text"], parent="cnv", tag="details_text13")
    dpg.bind_item_font("details_text13", font1)

    time_state_count = router_still_intime(router_name)
    for i in range(3):
        dpg.draw_text((120+200*i-20*(i==1), 300+305), ["OK", "MEDIUM", "CRITICAL"][i]+f" — {time_state_count[i]} мин.", size=20, color=(180*(i!=0), 180*(i!=2), 70), parent="cnv", tag=f"details_text13{i}")
        dpg.bind_item_font(f"details_text13{i}", font1)

def wrap_sentence(text: str, max_len: int) -> str:
    words = text.split()
    if not words:
        return ""

    lines = []
    current_line = []
    current_len = 0

    for word in words:
        if len(word) > max_len:
            if current_line:
                lines.append(" ".join(current_line))
                current_line = []
                current_len = 0
            lines.append(word)
            continue

        space_len = 1 if current_line else 0

        if current_len + space_len + len(word) <= max_len:
            current_line.append(word)
            current_len += space_len + len(word)
        else:
            lines.append(" ".join(current_line))
            current_line = [word]
            current_len = len(word)

    if current_line:
        lines.append(" ".join(current_line))

    return "\n".join(lines)

def moving_average_5(data: list[float]) -> list[float]:
    if not data:
        return []
    
    result = []
    n = len(data)
    
    for i in range(n):
        # Определяем границы окна: 2 элемента слева и 2 справа (включая текущий)
        start = max(0, i - 2)
        end = min(n, i + 3)  # +3, так как правая граница среза не включается
        
        window = data[start:end]
        avg = sum(window) / len(window)
        result.append(avg)
        
    return result

def recomendations_card():
    global recomd_table_params
    
    dpg.draw_text((80, 80), "Рекомендации", size=30, color=selected_theme["Main_Text"], parent="cnv", tag="recomend_text1")
    dpg.bind_item_font("recomend_text1", font1)

    dpg.draw_rectangle((80, 130), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", rounding=35, thickness=3)
    dpg.draw_rectangle((80, 400), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)
        
    dpg.draw_rectangle((82, 300), (918, 548), fill=selected_theme["Card_Bgr"], color=(0, 0, 0, 0), parent="cnv")

    for i in range(4):
        dpg.draw_text((110+200*i, 145), ["Приоритет", "Объект", "Проблема", "Рекомендация"][i], size=24, color=selected_theme["Notmain_text"], parent="cnv", tag=f"recomend_text2{i}")
        dpg.bind_item_font(f"recomend_text2{i}", font1)

        if(i): dpg.draw_line((80+200*i, 130), (80+200*i, 550), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")

    dpg.draw_line((80, 185), (920, 185), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")

    recomd_table_params = sort_recommendations(build_recommendations())

    for i in range(4):
        for j in range(len(recomd_table_params)):
            if(180+67+70*(j)-routers_scroll_coord<230 or 180+67+70*(j)-routers_scroll_coord>515): continue
            priority = 2-["высокий", "средний", "низкий"].index(recomd_table_params[j]["priority"])

            dpg.draw_text((95+200*i, 195+70*j-routers_scroll_coord), wrap_sentence(recomd_table_params[j][["priority", "object", "problem", "recommendation"][i]], [0, 10, 25, 20][i]), size=[30, 16, 14, 16][i], color=selected_theme["Notmain_text"] if i!=0 else (180*(priority!=0), 180*(priority!=2), 70), parent="cnv", tag=f"recomend_text3{i}{j}")
            dpg.bind_item_font(f"recomend_text3{i}{j}", font1)

            dpg.draw_line((80, 260+70*j-routers_scroll_coord), (920, 260+70*j-routers_scroll_coord), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")

    dpg.draw_text((80, 580), "Используйте колесико мыши для прокрутки", size=20, color=selected_theme["Dark_text"], parent="cnv", tag="recomend_text4")
    dpg.bind_item_font("recomend_text4", font1)

def notifications_card():
    global click, noti_table_params

    dpg.draw_text((80, 80), "Уведомления", size=30, color=selected_theme["Main_Text"], parent="cnv", tag="noti_text1")
    dpg.bind_item_font("noti_text1", font1)

    table_params1 = build_notifications()
    noti_table_params = []

    for i in range(len(table_params1)):
        if(i not in completed_notification):
            noti_table_params.append(table_params1[i])

    dpg.draw_rectangle((80, 130), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", rounding=35, thickness=3)
    dpg.draw_rectangle((80, 400), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)
        
    dpg.draw_rectangle((82, 300), (918, 548), fill=selected_theme["Card_Bgr"], color=(0, 0, 0, 0), parent="cnv")

    if(len(noti_table_params)==0):
        dpg.draw_text((270, 320), "Нет активных уведомлений", size=33, color=selected_theme["Dark_text"], parent="cnv", tag="noti_text3")
        dpg.bind_item_font("noti_text3", font1)
        return 0

    for i in range(6):
        dpg.draw_text((105+130*i, 145), ["Время", "Роутер", "Район", "Статус", "Причина", "Действие"][i], size=24, color=selected_theme["Notmain_text"], parent="cnv", tag=f"noti_text2{i}")
        dpg.bind_item_font(f"noti_text2{i}", font1)

        if(i): dpg.draw_line((90+130*i, 130), (90+130*i, 550), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")

    dpg.draw_line((80, 185), (920, 185), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")
    
    for i in range(6):
        for j in range(len(noti_table_params)):
            if(180+67+60*(j)-routers_scroll_coord<230 or 180+67+60*(j)-routers_scroll_coord>515): continue

            if(i==0): dpg.draw_text((100+130*i, 205+60*j-routers_scroll_coord), wrap_sentence(noti_table_params[j][["time"][i]][-8: -3], 10), size=26-5, color=selected_theme["Notmain_text"], parent="cnv", tag=f"noti_text3{i}{j}")
            elif(i<5): dpg.draw_text((100+130*i, 205+60*j-routers_scroll_coord), wrap_sentence(noti_table_params[j][["time", "router_id", "district", "status", "cause"][i]], 10), size=26-len(noti_table_params[j][["time", "router_id", "district", "status", "cause"][i]]), color=selected_theme["Notmain_text"], parent="cnv", tag=f"noti_text3{i}{j}")
            elif(100+130*i<mouseCoords[0]<230+130*i and 205+60*j-routers_scroll_coord<mouseCoords[1]<235+60*j-routers_scroll_coord and i==5):
                if(click):
                    completed_notification.append(table_params1.index(noti_table_params[j]))
                    click = 0
                    continue
                if(not click): dpg.draw_text((100+130*i, 205+60*j-routers_scroll_coord), "[Обработать]", size=20, color=selected_theme["Dark_text"], parent="cnv", tag=f"noti_text3{i}{j}")
       
            else: dpg.draw_text((100+130*i, 205+60*j-routers_scroll_coord), "[Обработать]", size=20, color=selected_theme["Main_Text"], parent="cnv", tag=f"noti_text3{i}{j}")
            dpg.bind_item_font(f"noti_text3{i}{j}", font1)
            
            dpg.draw_line((80, 245+60*j-routers_scroll_coord), (920, 245+60*j-routers_scroll_coord), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")

    dpg.draw_text((80, 585), "После нажатия «Обработать» уведомление уходит в «Историю»", size=20, color=selected_theme["Dark_text"], parent="cnv", tag="noti_text5")
    dpg.bind_item_font("noti_text5", font1)

def history_card():
    global click, noti_table_params, hist_table_params, routers_scroll_coord

    dpg.draw_text((80, 80), "История уведомлений", size=30, color=selected_theme["Main_Text"], parent="cnv", tag="hist_text1")
    dpg.bind_item_font("hist_text1", font1)

    dpg.draw_rectangle((80, 130), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", rounding=35, thickness=3)
    dpg.draw_rectangle((80, 400), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", thickness=3)
    
    dpg.draw_rectangle((82, 300), (918, 548), fill=selected_theme["Card_Bgr"], color=(0, 0, 0, 0), parent="cnv")

    table_params1 = build_notifications()
    hist_table_params = []

    for i in range(len(table_params1)):
        if(i in completed_notification):
            hist_table_params.append(table_params1[i])

    if(len(hist_table_params)==0):
        dpg.draw_text((240, 320), "Нет завершенных уведомлений", size=33, color=selected_theme["Dark_text"], parent="cnv", tag="hist_text3")
        dpg.bind_item_font("hist_text3", font1)
        return 0

    for i in range(6):
        dpg.draw_text((105+130*i, 145), ["Время", "Роутер", "Район", "Статус", "Причина", "Состояние"][i], size=24, color=selected_theme["Notmain_text"], parent="cnv", tag=f"hist_text2{i}")
        dpg.bind_item_font(f"hist_text2{i}", font1)

        if(i): dpg.draw_line((90+130*i, 130), (90+130*i, 550), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")

    dpg.draw_line((80, 185), (920, 185), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")
    
    for i in range(6):
        for j in range(len(hist_table_params)):
            if(180+67+60*(j)-routers_scroll_coord<230 or 180+67+60*(j)-routers_scroll_coord>515): continue

            if(i==0): dpg.draw_text((100+130*i, 205+60*j-routers_scroll_coord), wrap_sentence(hist_table_params[j][["time"][i]][-8: -3], 10), size=26-5, color=selected_theme["Notmain_text"], parent="cnv", tag=f"hist_text3{i}{j}")
            elif(i<5): dpg.draw_text((100+130*i, 205+60*j-routers_scroll_coord), wrap_sentence(hist_table_params[j][["time", "router_id", "district", "status", "cause"][i]], 10), size=26-len(hist_table_params[j][["time", "router_id", "district", "status", "cause"][i]]), color=selected_theme["Notmain_text"], parent="cnv", tag=f"hist_text3{i}{j}")
            else: dpg.draw_text((100+130*i, 205+60*j-routers_scroll_coord), "Завершено", size=20, color=selected_theme["Main_Text"], parent="cnv", tag=f"hist_text3{i}{j}")
            dpg.bind_item_font(f"hist_text3{i}{j}", font1)
            
            dpg.draw_line((80, 245+60*j-routers_scroll_coord), (920, 245+60*j-routers_scroll_coord), color=selected_theme["Card_Brdr"], thickness=3, parent="cnv")

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))

def _map_classify(reading):
    if not reading:
        return "OK"
    ping = reading.get("ping_ms", 0)
    down = reading.get("download_mbps", 0)
    up   = reading.get("upload_mbps", 0)
    loss = reading.get("packet_loss", 0)
    jit  = reading.get("jitter_ms", 0)
    if ping > _MAP_PING_CRIT or down < _MAP_DOWN_CRIT or up < _MAP_UP_CRIT or loss > _MAP_LOSS_CRIT or jit > _MAP_JIT_CRIT:
        return "CRITICAL"
    if ping > _MAP_PING_MED or down < _MAP_DOWN_MED or up < _MAP_UP_MED or loss > _MAP_LOSS_MED or jit > _MAP_JIT_MED:
        return "MEDIUM"
    return "OK"

def _map_collect_data():
    coords = {r[0]: {"lat": r[3], "lon": r[4], "district": r[2], "location": r[1]} for r in ROUTERS}

    latest = {}
    for rid, readings in by_router.items():
        if readings:
            latest[rid] = _map_classify(readings[-1])

    district_crit = {}
    for rid, status in latest.items():
        if status == "CRITICAL":
            district_crit.setdefault(coords[rid]["district"], []).append(rid)
    mass = {d: rids for d, rids in district_crit.items() if len(rids) >= 3}

    stats = {}
    for rid, status in latest.items():
        d = coords[rid]["district"]
        if d not in stats:
            stats[d] = {"total": 0, "problem": 0, "critical": 0}
        stats[d]["total"] += 1
        if status != "OK":
            stats[d]["problem"] += 1
        if status == "CRITICAL":
            stats[d]["critical"] += 1

    problem_addrs = []
    for rid, status in latest.items():
        if status == "OK":
            continue
        c = coords[rid]
        dist = haversine_km(c["lat"], c["lon"], DISPATCH_CENTER[0], DISPATCH_CENTER[1])
        problem_addrs.append({
            "rid": rid, "location": c["location"], "district": c["district"],
            "status": status, "distance_km": dist,
        })
    problem_addrs.sort(key=lambda x: x["distance_km"])

    return latest, coords, mass, stats, problem_addrs

def map_card():
    global mouseCoords, click

    dpg.draw_text((80, 80), "Устройства на карте", size=30, color=selected_theme["Main_Text"], parent="cnv", tag="map_text1")
    dpg.bind_item_font("map_text1", font1)

    mx1, my1, mx2, my2 = 80, 130, 720, 400
    dpg.draw_rectangle((mx1, my1), (mx2, my2), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", rounding=20, thickness=3)

    pad = 20
    ix1, iy1, ix2, iy2 = mx1 + pad, my1 + pad, mx2 - pad, my2 - pad

    for k in range(1, 5):
        gx = ix1 + (ix2 - ix1) * k / 5
        gy = iy1 + (iy2 - iy1) * k / 5
        dpg.draw_line((gx, iy1), (gx, iy2), color=selected_theme["Card_Brdr"], parent="cnv", thickness=1)
        dpg.draw_line((ix1, gy), (ix2, gy), color=selected_theme["Card_Brdr"], parent="cnv", thickness=1)

    latest, coords, mass, stats, problem_addrs = _map_collect_data()

    lats = [c["lat"] for c in coords.values()]
    lons = [c["lon"] for c in coords.values()]
    lat_min, lat_max = min(lats) - 0.004, max(lats) + 0.004
    lon_min, lon_max = min(lons) - 0.004, max(lons) + 0.004

    def project(lat, lon):
        px = ix1 + (lon - lon_min) / (lon_max - lon_min) * (ix2 - ix1)
        py = iy1 + (lat_max - lat) / (lat_max - lat_min) * (iy2 - iy1)
        return px, py

    def clamp_zone(x1, y1, x2, y2, margin):
        x1 = max(ix1 + margin, min(x1, ix2 - margin))
        y1 = max(iy1 + margin, min(y1, iy2 - margin))
        x2 = max(ix1 + margin, min(x2, ix2 - margin))
        y2 = max(iy1 + margin, min(y2, iy2 - margin))
        return x1, y1, x2, y2

    # ---- скопления MEDIUM (не входящие в массовые) ----
    district_problem = {}
    for rid, status in latest.items():
        if status in ("MEDIUM", "CRITICAL"):
            district_problem.setdefault(coords[rid]["district"], []).append(rid)

    for district, rids in district_problem.items():
        if district in mass:
            continue
        medium_only = [r for r in rids if latest[r] == "MEDIUM"]
        if len(medium_only) < 2:
            continue
        pts = [project(coords[r]["lat"], coords[r]["lon"]) for r in medium_only]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x1, y1, x2, y2 = clamp_zone(min(xs) - 14, min(ys) - 14, max(xs) + 14, max(ys) + 14, 4)
        dpg.draw_rectangle((x1, y1), (x2, y2), color=(180, 180, 70, 160), fill=(180, 180, 70, 30), parent="cnv", rounding=12, thickness=2)

    # ---- массовые нарушения (CRITICAL) ----
    for district, rids in mass.items():
        pts = [project(coords[r]["lat"], coords[r]["lon"]) for r in rids]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x1, y1, x2, y2 = clamp_zone(min(xs) - 18, min(ys) - 18, max(xs) + 18, max(ys) + 18, 4)
        dpg.draw_rectangle((x1, y1), (x2, y2), color=(180, 0, 70, 200), fill=(180, 0, 70, 40), parent="cnv", rounding=12, thickness=2)

    dcx, dcy = project(*DISPATCH_CENTER)
    dpg.draw_circle((dcx, dcy), 8, color=(255, 200, 0), fill=(255, 200, 0), parent="cnv")
    dpg.draw_text((dcx + 12, dcy - 8), "Диспетчерский центр", size=14, color=selected_theme["Notmain_text"], parent="cnv", tag="map_dc_label")
    dpg.bind_item_font("map_dc_label", font1)

    point_positions = []
    for rid in latest:
        c = coords[rid]
        color = MAP_STATUS_COLOR[latest[rid]]
        x, y = project(c["lat"], c["lon"])
        dpg.draw_circle((x, y), 7, color=color, fill=color, parent="cnv")
        dpg.draw_circle((x, y), 11, color=(color[0], color[1], color[2], 90), parent="cnv", thickness=2)
        point_positions.append((rid, x, y))

    hovered_rid = None
    hover_x = hover_y = 0
    for rid, px, py in point_positions:
        if math.hypot(mouseCoords[0] - px, mouseCoords[1] - py) <= 14:
            hovered_rid = rid
            hover_x, hover_y = px, py
            break

    if hovered_rid:
        c = coords[hovered_rid]
        readings = by_router.get(hovered_rid, [])
        reading = readings[-1] if readings else {}
        status = latest[hovered_rid]
        ping = reading.get("ping_ms", "—")
        down = reading.get("download_mbps", "—")
        loss = reading.get("packet_loss", "—")

        tt_w, tt_h = 230, 92
        tx = hover_x + 18
        ty = hover_y - tt_h - 8
        if tx + tt_w > mx2 - 8:
            tx = hover_x - tt_w - 18
        if ty < my1 + 8:
            ty = hover_y + 18
        if tx < mx1 + 8:
            tx = mx1 + 8
        if ty + tt_h > my2 - 8:
            ty = my2 - tt_h - 8

        dpg.draw_rectangle((tx, ty), (tx + tt_w, ty + tt_h),
                           fill=selected_theme["Card_Bgr"],
                           color=MAP_STATUS_COLOR.get(status, selected_theme["Card_Brdr"]),
                           parent="cnv", rounding=8, thickness=2)
        dpg.draw_text((tx + 10, ty + 8), hovered_rid, size=18, color=selected_theme["Main_Text"], parent="cnv", tag="map_tt_id")
        dpg.bind_item_font("map_tt_id", font1)
        dpg.draw_text((tx + 10, ty + 30), c["location"][:32], size=13, color=selected_theme["Notmain_text"], parent="cnv", tag="map_tt_loc")
        dpg.bind_item_font("map_tt_loc", font1)
        dpg.draw_text((tx + 10, ty + 48), c["district"] + " · " + status, size=13, color=MAP_STATUS_COLOR.get(status, selected_theme["Dark_text"]), parent="cnv", tag="map_tt_dist")
        dpg.bind_item_font("map_tt_dist", font1)
        dpg.draw_text((tx + 10, ty + 68), f"ping {ping} · down {down} · loss {loss}", size=12, color=selected_theme["Notmain_text"], parent="cnv", tag="map_tt_metrics")
        dpg.bind_item_font("map_tt_metrics", font1)

    legend_y = my2 + 18
    for i, (label, color) in enumerate(MAP_STATUS_COLOR.items()):
        lx = 100 + 140 * i
        dpg.draw_circle((lx, legend_y), 7, color=color, fill=color, parent="cnv")
        dpg.draw_text((lx + 12, legend_y - 8), label, size=16, color=selected_theme["Notmain_text"], parent="cnv", tag=f"map_legend_{i}")
        dpg.bind_item_font(f"map_legend_{i}", font1)

    if not problem_addrs:
        dpg.draw_text((560, legend_y - 8), "все устройства в норме", size=16, color=selected_theme["Dark_text"], parent="cnv", tag="map_all_ok")
        dpg.bind_item_font("map_all_ok", font1)

    dpg.draw_text((740, 130), "Районы", size=28, color=selected_theme["Notmain_text"], parent="cnv", tag="map_text2")
    dpg.bind_item_font("map_text2", font1)

    districts_sorted = sorted(stats.items(), key=lambda x: -x[1]["critical"] / max(x[1]["total"], 1))

    for i, (dist, s) in enumerate(districts_sorted):
        y = 175 + i * 45
        crit_pct = int(100 * s["critical"] / max(s["total"], 1))
        prob_pct = int(100 * s["problem"] / max(s["total"], 1))
        is_mass = dist in mass
        if is_mass:
            dpg.draw_circle((732, y + 9), 5, color=(180, 0, 70), fill=(180, 0, 70), parent="cnv")

        dpg.draw_text((745, y), dist, size=18, color=selected_theme["Main_Text"], parent="cnv", tag=f"map_dist_{i}")
        dpg.bind_item_font(f"map_dist_{i}", font1)

        pct_str = f"{crit_pct}% crit · {prob_pct}% prob ({s['problem']} из {s['total']})"
        if is_mass:
            pct_str += "   массовое"
        dpg.draw_text((745, y + 22), pct_str, size=14,
                      color=(180, 0, 70) if is_mass else selected_theme["Dark_text"],
                      parent="cnv", tag=f"map_dist_pct_{i}")
        dpg.bind_item_font(f"map_dist_pct_{i}", font1)

    dpg.draw_text((80, 428), "Проблемные адреса (по расстоянию до диспетчерского центра)", size=16,
                  color=selected_theme["Notmain_text"], parent="cnv", tag="map_addr_hdr")
    dpg.bind_item_font("map_addr_hdr", font1)

    col_x = [80, 200, 500, 640, 780]
    for i, h in enumerate(["Роутер", "Адрес", "Район", "Статус", "Расст."]):
        dpg.draw_text((col_x[i], 455), h, size=14, color=selected_theme["Dark_text"], parent="cnv", tag=f"map_ah_{i}")
        dpg.bind_item_font(f"map_ah_{i}", font1)

    dpg.draw_line((80, 472), (920, 472), color=selected_theme["Card_Brdr"], parent="cnv", thickness=2)

    if not problem_addrs:
        dpg.draw_text((80, 490), "Проблемных устройств нет", size=18, color=selected_theme["Dark_text"], parent="cnv", tag="map_no_problems")
        dpg.bind_item_font("map_no_problems", font1)
        return

    more_y = 482 + 3 * 22
    expand = False
    if len(problem_addrs) > 3:
        if 70 < mouseCoords[0] < 260 and more_y - 8 < mouseCoords[1] < more_y + 20:
            expand = True

    if expand:
        show_count = min(len(problem_addrs), 6)
        row_start = 478
        row_step = 13
        row_size = 12
    else:
        show_count = min(len(problem_addrs), 3)
        row_start = 482
        row_step = 22
        row_size = 14

    for i, addr in enumerate(problem_addrs[:show_count]):
        y = row_start + i * row_step
        dpg.draw_text((col_x[0], y), addr["rid"], size=row_size + 2, color=selected_theme["Notmain_text"], parent="cnv", tag=f"map_ar_{i}_0")
        dpg.bind_item_font(f"map_ar_{i}_0", font1)
        dpg.draw_text((col_x[1], y), addr["location"], size=row_size, color=selected_theme["Notmain_text"], parent="cnv", tag=f"map_ar_{i}_1")
        dpg.bind_item_font(f"map_ar_{i}_1", font1)
        dpg.draw_text((col_x[2], y), addr["district"], size=row_size, color=selected_theme["Notmain_text"], parent="cnv", tag=f"map_ar_{i}_2")
        dpg.bind_item_font(f"map_ar_{i}_2", font1)
        dpg.draw_text((col_x[3], y), addr["status"], size=row_size, color=MAP_STATUS_COLOR.get(addr["status"], selected_theme["Notmain_text"]), parent="cnv", tag=f"map_ar_{i}_3")
        dpg.bind_item_font(f"map_ar_{i}_3", font1)
        dpg.draw_text((col_x[4], y), f"{addr['distance_km']:.1f} км", size=row_size, color=selected_theme["Notmain_text"], parent="cnv", tag=f"map_ar_{i}_4")
        dpg.bind_item_font(f"map_ar_{i}_4", font1)

    if len(problem_addrs) > 3 and not expand:
        dpg.draw_text((80, more_y), f"... и ещё {len(problem_addrs) - 3}  (наведите, чтобы раскрыть)",
                      size=14, color=selected_theme["Dark_text"], parent="cnv", tag="map_more")
        dpg.bind_item_font("map_more", font1)

    dpg.draw_text((80, 600), "Диспетчерский центр: г. Екатеринбург, ул. и дом Вашего центра", size=16, color=selected_theme["Dark_text"], parent="cnv", tag="map_dispatch_addr")
    dpg.bind_item_font("map_dispatch_addr", font1)

def _open_in_explorer(path):
    """Открывает папку с файлом и выделяет сам файл в проводнике любой ОС."""
    path = os.path.abspath(path)
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", path])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
    except Exception:
        pass

def _save_workbook(wb, name):
    path = f"{name}_{_dt.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    wb.save(path)
    return path

def _style_header(ws, headers):
    for col, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=col, value=h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="DC285A")
        c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 22

def _autosize(ws):
    for col in ws.columns:
        max_len = max((len(str(c.value)) if c.value is not None else 0) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 3, 45)

def export_routers_report():
    wb = Workbook()
    ws = wb.active
    ws.title = "Роутеры"
    headers = ["ID", "Адрес", "Район", "Ping, мс", "Download, Мбит/с",
               "Upload, Мбит/с", "Потери, %", "Jitter, мс", "Статус"]
    _style_header(ws, headers)

    for row in get_now_routers(0):
        ws.append(row)

    _autosize(ws)
    return _save_workbook(wb, "routers")

def export_notifications_report():
    wb = Workbook()
    ws = wb.active
    ws.title = "Оповещения"
    headers = ["Время", "Роутер", "Район", "Статус", "Причина"]
    _style_header(ws, headers)

    for n in build_notifications():
        ws.append([n["time"], n["router_id"], n["district"], n["status"], n["cause"]])

    _autosize(ws)
    return _save_workbook(wb, "notifications")

def export_districts_report():
    wb = Workbook()
    ws = wb.active
    ws.title = "Районы"
    headers = ["Район", "Всего роутеров", "Проблемных сейчас", "Доля проблемных, %"]
    _style_header(ws, headers)

    percents = get_percent_by_raion()
    statuses = get_routers_time_statuses()

    counts, problem_counts = {}, {}
    for i in range(10):
        rid = f"RTR-00{i+1}" if i + 1 < 10 else f"RTR-0{i+1}"
        district = by_router[rid][0]["district"]
        counts[district] = counts.get(district, 0) + 1
        if statuses[i][-1] in ("MEDIUM", "CRITICAL"):
            problem_counts[district] = problem_counts.get(district, 0) + 1

    for district, pct in percents.items():
        ws.append([district, counts.get(district, 0), problem_counts.get(district, 0), pct])

    _autosize(ws)
    return _save_workbook(wb, "districts")

def export_recommendations_report():
    wb = Workbook()
    ws = wb.active
    ws.title = "Рекомендации"
    headers = ["Приоритет", "Объект", "Проблема", "Рекомендация"]
    _style_header(ws, headers)

    for r in build_recommendations():
        ws.append([r["priority"], r["object"], r["problem"], r["recommendation"]])

    _autosize(ws)
    return _save_workbook(wb, "recommendations")

def excel_card():
    global click

    dpg.draw_text((80, 80), "Выгрузка в Excel", size=30, color=selected_theme["Main_Text"], parent="cnv", tag="excel_text1")
    dpg.bind_item_font("excel_text1", font1)

    dpg.draw_text((80, 122), "Выберите отчёт и скачайте в формате .xlsx", size=18, color=selected_theme["Notmain_text"], parent="cnv", tag="excel_text2")
    dpg.bind_item_font("excel_text2", font1)

    dpg.draw_rectangle((80, 160), (920, 550), fill=selected_theme["Card_Bgr"], color=selected_theme["Card_Brdr"], parent="cnv", rounding=35, thickness=3)

    reports = [
        ("Состояние роутеров", "Текущие показатели, статусы и адреса всех устройств"),
        ("История оповещений", "Все уведомления с причинами и временем"),
        ("Статистика по районам", "Число проблемных устройств и доля по районам"),
        ("Рекомендации", "Приоритеты действий и причины проблем"),
    ]

    for i, (title, desc) in enumerate(reports):
        row, col = i // 2, i % 2
        x1, y1 = 105 + col * 410, 185 + row * 130
        x2, y2 = x1 + 400, y1 + 115

        selected = (i == _excel_selected[0])
        hover = x1 < mouseCoords[0] < x2 and y1 < mouseCoords[1] < y2

        if hover:
            dpg.draw_rectangle((x1, y1), (x2, y2), color=(255, 90, 60), fill=selected_theme["Card_Bgr"], parent="cnv", rounding=15, thickness=3)
            if click:
                _excel_selected[0] = i
                _excel_status[0] = ""
                click = 0
        elif selected:
            dpg.draw_rectangle((x1, y1), (x2, y2), color=(220, 40, 90), fill=selected_theme["Card_Bgr"], parent="cnv", rounding=15, thickness=3)
        else:
            dpg.draw_rectangle((x1, y1), (x2, y2), color=selected_theme["Card_Brdr"], fill=selected_theme["Card_Bgr"], parent="cnv", rounding=15, thickness=2)

        dpg.draw_text((x1 + 20, y1 + 20), title, size=22, color=selected_theme["Main_Text"], parent="cnv", tag=f"excel_t{i}")
        dpg.bind_item_font(f"excel_t{i}", font1)
        dpg.draw_text((x1 + 20, y1 + 55), wrap_sentence(desc, 40), size=15, color=selected_theme["Notmain_text"], parent="cnv", tag=f"excel_d{i}")
        dpg.bind_item_font(f"excel_d{i}", font1)

        if selected:
            dpg.draw_circle((x2 - 22, y1 + 22), 8, color=(220, 40, 90), fill=(220, 40, 90), parent="cnv")

    btn_x1, btn_y1, btn_x2, btn_y2 = 350, 475, 650, 520
    btn_hover = btn_x1 < mouseCoords[0] < btn_x2 and btn_y1 < mouseCoords[1] < btn_y2
    btn_color = (255, 90, 60) if btn_hover else (220, 40, 90)

    dpg.draw_rectangle((btn_x1, btn_y1), (btn_x2, btn_y2), color=btn_color, fill=btn_color, parent="cnv", rounding=10, thickness=2)
    dpg.draw_text((btn_x1 + 75, btn_y1 + 10), "Скачать .xlsx", size=22, color=(255, 255, 255), parent="cnv", tag="excel_btn_text")
    dpg.bind_item_font("excel_btn_text", font1)

    if btn_hover and click:
        idx = _excel_selected[0]
        try:
            if idx == 0:
                path = export_routers_report()
            elif idx == 1:
                path = export_notifications_report()
            elif idx == 2:
                path = export_districts_report()
            else:
                path = export_recommendations_report()

            _excel_status[0] = f"Файл сохранён: {path}"
            if path:
                _open_in_explorer(path)          # ← добавить эту строку
        except Exception as e:
            _excel_status[0] = f"Ошибка: {e}"
        click = 0

    if _excel_status[0]:
        dpg.draw_text((80, 560), _excel_status[0], size=16, color=selected_theme["Dark_text"], parent="cnv", tag="excel_status")
        dpg.bind_item_font("excel_status", font1)

def resource_path(relative_path):
    """Получает правильный путь к ресурсам и при разработке, и в .exe"""
    try:
        # PyInstaller создает временную папку и сохраняет путь в _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)


window_size = [1000, 700]

dpg.create_context()
dpg.create_viewport(title="Интеллектуальная система мониторинга", width=window_size[0], height=window_size[1], resizable=False, vsync=True)

with dpg.font_registry():
    with dpg.font(resource_path("DejaVuSans-Bold.ttf"), 70) as font1:
        dpg.add_font_range_hint(dpg.mvFontRangeHint_Default)
    with dpg.font(resource_path("DejaVuSans.ttf"), 70) as font2:
            dpg.add_font_range_hint(dpg.mvFontRangeHint_Default)
    with dpg.font(resource_path("DejaVuSans-Bold.ttf"), 20) as font3:
            dpg.add_font_range_hint(dpg.mvFontRangeHint_Default)
    with dpg.font(resource_path("DejaVuSans-Bold.ttf"), 22) as font4:
        dpg.add_font_range_hint(dpg.mvFontRangeHint_Default)
    with dpg.font(resource_path("DejaVuSans-Bold.ttf"), 16) as font5:
        dpg.add_font_range_hint(dpg.mvFontRangeHint_Default)

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("logo.png"))
    dpg.add_static_texture(w, h, data, tag="logo")

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("rus_map.png"))
    dpg.add_static_texture(w, h, data, tag="rus_map")

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("hist_icon.png"))
    dpg.add_static_texture(w, h, data, tag="hist_icon")

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("noti_icon.png"))
    dpg.add_static_texture(w, h, data, tag="noti_icon")

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("stat_icon.png"))
    dpg.add_static_texture(w, h, data, tag="stat_icon")

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("rout_icon.png"))
    dpg.add_static_texture(w, h, data, tag="rout_icon")

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("info_icon.png"))
    dpg.add_static_texture(w, h, data, tag="info_icon")

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("reco_icon.png"))
    dpg.add_static_texture(w, h, data, tag="reco_icon")

with dpg.texture_registry():
    w, h, channels, data = dpg.load_image(resource_path("excl_icon.png"))
    dpg.add_static_texture(w, h, data, tag="excl_icon")

for i in range(1, 5):
    with dpg.texture_registry():
        w, h, channels, data = dpg.load_image(resource_path(f"btn_icon{i}.png"))
        dpg.add_static_texture(w, h, data, tag=f"btn_icon{i}.png")

with dpg.window(tag="mainwindow"):
    dpg.add_drawlist(width=window_size[0], height=window_size[1]-4, pos=(0, 0), tag="cnv")

    # with dpg.item_handler_registry(tag="render_handler"):
    #     dpg.add_item_visible_handler(callback=update_interface)

    # dpg.bind_item_handler_registry("cnv", "render_handler")

    filtr_params = get_filter_params()

    create_fall_list(206, 135, 123, "period", filtr_params[0])
    create_fall_list(341, 135, 196, "adress", filtr_params[1])
    create_fall_list(549, 135, 110, "status", filtr_params[2])

    router_list = []
    for router_num in range(1, 11): router_list.append(f"RTR-00{router_num}" if router_num<10 else f"RTR-0{router_num}")
    create_fall_list(370, 80, 210, "router_list", router_list, another_font=1, height=28)

    create_fall_list(330, 165, 110, "metric", ["ping", "down", "up", "loss", "jitter"], another_font=2, height=22)

    create_btn(671, 135, 124, "Сбросить", "btn1")

with dpg.theme() as no_pad:
    with dpg.theme_component(dpg.mvWindowAppItem):
        dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 0, 0)

with dpg.handler_registry():
    dpg.add_mouse_move_handler(callback=mouse_manager)
    dpg.add_mouse_click_handler(callback=mouse_manager)
    dpg.add_mouse_release_handler(callback=mouse_manager)
    dpg.add_mouse_wheel_handler(callback=on_wheel)

dpg.bind_item_theme("mainwindow", no_pad)

dpg.set_primary_window("mainwindow", True)
dpg.setup_dearpygui()
dpg.show_viewport()

while dpg.is_dearpygui_running():
    # 1. Сначала полностью перерисовываем логику холста
    update_interface()

    check_new_notifications()
    
    # 2. Затем выводим уже готовый собранный кадр
    dpg.render_dearpygui_frame()

dpg.destroy_context()
