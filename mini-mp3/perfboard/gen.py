# Perfboard layout generator: 18 cols (A-R) x 24 rows, module-side view + mirrored screen-side view
import string
COLS, ROWS, P = 18, 24, 30
L = string.ascii_uppercase[:COLS]
def cr(h):  # "Q10" -> (col idx 1.., row)
    return L.index(h[0]) + 1, int(h[1:])

NET = {'5V':'#d62728','GND':'#222','3V3':'#ff7f0e','I2S':'#9467bd','TFT':'#1f77b4',
       'SD':'#2ca02c','JOY':'#17becf','BAT':'#8c564b'}
# header pins: hole -> label
esp_l = ['3V3','GND','D15','D2','D4','RX2','TX2/17','D5','D18','D19','D21','RX0','TX0','D22','D23']
esp_r = ['VIN','GND','D13','D12','D14','D27','D26','D25','D33','D32','D35','D34','VN/39','VP/36','EN']
pins = {}
for i,n in enumerate(esp_l): pins[f'I{3+i}'] = n
for i,n in enumerate(esp_r): pins[f'R{3+i}'] = n
for c,n in zip('ABCDEF',['VIN','GND','LCK','DIN','BCK','SCK']): pins[f'{c}13'] = n
used_pins = {'I3','I4','I7','I9','I11','I12','I13','I16','I17','R3','R4','R5','R7','R8','R9','R10','R11','R12','R13','R14','R15',
             'A13','B13','C13','D13','E13','F13'}
# bare wire runs (bus): list of (from,to,net)
bus = [('A14','A23','5V'),('B14','B24','GND'),('B24','R24','GND')]
# solder bridges between adjacent holes
bridges = [('A13','A14'),('B13','B14'),('C13','C14'),('D13','D14'),('E13','E14'),('F13','F14'),
           ('I3','J3'),('I3','H3'),('I4','J4'),('I4','H4'),('I7','J7'),('I9','J9'),('I11','J11'),('I12','J12'),
           ('I13','J13'),('I16','J16'),('I17','J17'),
           ('R3','Q3'),('R5','Q5'),('R7','Q7'),('R8','Q8'),('R9','Q9'),('R10','Q10'),
           ('R11','Q11'),('R12','Q12'),('R13','Q13'),('R14','Q14'),('R15','Q15'),
           ('G15','G16'),('G19','G20'),('F19','G19'),('F20','G20'),('F19','F20')]
# parts: (ref, kind, a, b, value)
parts = [('C1','cer','A15','B15','100nF'),('C2','pol','A17','B17','100uF'),('C3','elec','A20','B20','10-22uF'),
         ('C4','cer','A19','B19','100nF'),('R1','res','G16','G19','100k'),('R2','res','G20','G24','100k'),
         ('C5','cer','F20','F24','100nF')]
# on-board insulated wires (module side)
wires = [('A22','Q3','5V','5V to ESP32 VIN'),('H4','H24','GND','ESP32 GND'),('F19','Q15','BAT','batt sense to GPIO39'),
         ('F14','B16','GND','DAC SCK to GND'),('C14','Q10','I2S','LCK-25'),('D14','Q12','I2S','DIN-32'),('E14','Q9','I2S','BCK-26')]
# off-board wire ends: hole -> (net, text, side) side: dir of stub
off = [('J3','3V3','TFT VCC'),('J4','GND','TFT GND'),('Q7','TFT','TFT SCL'),('Q5','TFT','TFT SDA'),('J13','TFT','TFT RES'),
       ('J16','TFT','TFT DC'),('J7','TFT','TFT CS'),('J9','TFT','TFT BLK'),
       ('J11','SD','SD SCK'),('J12','SD','SD MISO'),('J17','SD','SD MOSI'),('Q11','SD','SD CS'),('A21','5V','SD VCC'),('C24','GND','SD GND'),
       ('H3','3V3','JOY +5V pin'),('Q13','JOY','JOY VRx'),('Q14','JOY','JOY VRy'),('Q8','JOY','JOY SW'),('D24','GND','JOY GND'),
       ('A23','5V','MT3608 OUT+'),('B23','GND','MT3608 OUT-'),('G15','BAT','MT3608 IN+ (switched batt)')]

def panel(ox, oy, mirror, title, sub):
    o=[]
    def xy(h):
        c,r = cr(h) if isinstance(h,str) else h
        if mirror: c = COLS+1-c
        return ox+(c-0.5)*P, oy+(r-0.5)*P
    W,H = COLS*P, ROWS*P
    o.append(f'<text x="{ox}" y="{oy-62}" font-size="22" font-weight="700">{title}</text>')
    o.append(f'<text x="{ox}" y="{oy-40}" font-size="13" fill="#555">{sub}</text>')
    o.append(f'<rect x="{ox-8}" y="{oy-8}" width="{W+16}" height="{H+16}" rx="6" fill="#e9d9a6" stroke="#8a7a40"/>')
    for i in range(COLS):
        c = COLS-i if mirror else i+1
        x = ox+(i+0.5)*P
        for yy in (oy-16, oy+H+26):
            o.append(f'<text x="{x}" y="{yy}" font-size="13" text-anchor="middle" font-weight="700">{L[c-1]}</text>')
    for r in range(1,ROWS+1):
        y = oy+(r-0.5)*P+4
        o.append(f'<text x="{ox-14}" y="{y}" font-size="12" text-anchor="end">{r}</text>')
        o.append(f'<text x="{ox+W+14}" y="{y}" font-size="12">{r}</text>')
    for c in range(1,COLS+1):
        for r in range(1,ROWS+1):
            x,y = xy((c,r))
            o.append(f'<circle cx="{x}" cy="{y}" r="7" fill="#c98a3b"/><circle cx="{x}" cy="{y}" r="3" fill="#fff"/>')
    def rect(c0,r0,c1,r1,fill,stroke,label,dash=True):
        xa,ya = xy((c0,r0)); xb,yb = xy((c1,r1))
        x0,x1 = sorted([xa,xb]); 
        o.append(f'<rect x="{x0}" y="{ya}" width="{x1-x0}" height="{yb-ya}" rx="5" fill="{fill}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2" {"stroke-dasharray=\"7 5\"" if dash else ""}/>')
        o.append(f'<text x="{(x0+x1)/2}" y="{ya+18}" font-size="13" text-anchor="middle" fill="{stroke}" font-weight="700">{label}</text>')
    # module footprints (on module side; on screen side they are behind the board)
    rect(-0.44,0.7,7.44,13.8,'#7b3fa0','#7b3fa0','PCM5102A, soldered flat')
    rect(7.9,0.55,19.1,21.1,'#1f4e9a','#1f4e9a','ESP32, soldered flat (USB-C up)')
    # antenna zone
    xa,ya = xy((7.9,18.6)); xb,yb = xy((19.1,21.1)); x0,x1 = sorted([xa,xb])
    o.append(f'<rect x="{x0}" y="{ya}" width="{x1-x0}" height="{yb-ya}" fill="url(#hatch)" opacity="0.6"/>')
    o.append(f'<text x="{(x0+x1)/2}" y="{yb-8}" font-size="11" text-anchor="middle" fill="#1f4e9a">antenna: no bare wires here</text>')
    # bus wires
    for a,b,n in bus:
        (x1,y1),(x2,y2) = xy(a),xy(b)
        o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#aaa" stroke-width="7" stroke-linecap="round" opacity="{1 if mirror else 0.3}"/>')
        o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{NET[n]}" stroke-width="2" stroke-dasharray="4 4"/>')
    # bridges
    for a,b in bridges:
        (x1,y1),(x2,y2) = xy(a),xy(b)
        o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#9a9a9a" stroke-width="{11 if mirror else 6}" stroke-linecap="round" opacity="{1 if mirror else 0.55}"/>')
    # header pins
    for h,n in pins.items():
        x,y = xy(h)
        used = h in used_pins
        o.append(f'<rect x="{x-8}" y="{y-8}" width="16" height="16" fill="{"#111" if used else "#666"}"/>')
        if h[0] in 'AF' or h[0]=='B' or h[0] in 'CDE':
            pass
    # pin labels
    for h,n in pins.items():
        x,y = xy(h); c,_=cr(h)
        if h[0]=='I':
            anchor = 'end' if mirror else 'start'; dx = -(P+10) if mirror else (P+10)
        elif h[0]=='R':
            anchor = 'start' if mirror else 'start'; dx = (P+10) if mirror else 11
            if not mirror: dx = 11
        else:
            o.append(f'<text x="{x}" y="{y-12}" font-size="10" text-anchor="middle" font-weight="700" fill="#4a1d6a">{n}</text>'); continue
        if h[0]=='R' and not mirror:
            continue  # right edge: label outside later
        o.append(f'<text x="{x+dx}" y="{y+4}" font-size="9.5" text-anchor="{anchor}" stroke="#fff" stroke-width="3" paint-order="stroke" fill="{"#000" if h in used_pins else "#777"}" font-weight="{700 if h in used_pins else 400}">{n}</text>')
    # parts
    for ref,k,a,b,v in parts:
        (x1,y1),(x2,y2) = xy(a),xy(b)
        if mirror:
            o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#666" stroke-width="1.5" stroke-dasharray="2 3"/>')
            continue
        o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#555" stroke-width="2"/>')
        mx,my=(x1+x2)/2,(y1+y2)/2
        vert = abs(x1-x2)<1
        if k=='res':
            w,h = (12,38) if vert else (38,12)
            o.append(f'<rect x="{mx-w/2}" y="{my-h/2}" width="{w}" height="{h}" rx="4" fill="#d9c8a0" stroke="#333"/>')
        elif k=='cer':
            o.append(f'<ellipse cx="{mx}" cy="{my}" rx="{7 if vert else 11}" ry="{11 if vert else 7}" fill="#f2b233" stroke="#333"/>')
        else:
            o.append(f'<circle cx="{mx}" cy="{my}" r="11" fill="{"#2b2b2b" if k=="pol" else "#2350a8"}" stroke="#000"/>')
            o.append(f'<text x="{x1+ (0 if vert else 0)}" y="{y1-9}" font-size="13" font-weight="700" fill="#c00" text-anchor="middle">+</text>')
        lx_ = mx-16 if ref=='C5' else (mx+16 if vert else mx+22)
        anc = 'end' if ref=='C5' else 'start'
        ly_ = my+4 if vert else my+4
        if not vert: lx_, anc, ly_ = mx+18, 'start', my-12
        o.append(f'<text x="{lx_}" y="{ly_}" font-size="10.5" font-weight="700" text-anchor="{anc}" stroke="#fff" stroke-width="3" paint-order="stroke">{ref} {v}</text>')
    # on-board wires
    for a,b,n,t in wires:
        (x1,y1),(x2,y2) = xy(a),xy(b)
        if mirror:
            o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{NET[n]}" stroke-width="3.2" stroke-linecap="round" opacity="0.85"/>')
        else:
            o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{NET[n]}" stroke-width="1.5" stroke-dasharray="3 4" opacity="0.6"/>')
        for x,y in ((x1,y1),(x2,y2)):
            o.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{NET[n]}"/>')
    # off-board ends
    for h,n,t in off:
        x,y = xy(h)
        o.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#fff" stroke="{NET[n]}" stroke-width="3.5"/>')
    return '\n'.join(o)

def callouts(ox, oy):
    # label off-board ends in a list next to module-side panel, with leader lines
    o=[]
    def xy(h):
        c,r = cr(h); return ox+(c-0.5)*P, oy+(r-0.5)*P
    W=COLS*P
    # right-edge ESP pin labels outside the board
    for h,n in pins.items():
        if h[0]=='R':
            x,y = xy(h)
            o.append(f'<text x="{ox+W+30}" y="{y+4}" font-size="10" fill="{"#000" if h in used_pins else "#888"}" font-weight="{700 if h in used_pins else 400}">{n}</text>')
    return '\n'.join(o)

ox1, oy1 = 70, 140
ox2 = ox1 + COLS*P + 150
s = []
s.append(panel(ox1, oy1, False, 'MODULE SIDE (faces back of case)',
               'ESP32 + DAC solder flat here. Row 1 = top (USB-C end). Dashed wires are on the other side.'))
s.append(callouts(ox1, oy1))
s.append(panel(ox2, oy1, True, 'SCREEN SIDE (solder side, faces TFT)',
               'Board flipped: column A is on the RIGHT. ALL wires, buses and bridges go on this side.'))

# legend + off-board table
lx, ly = ox2 + COLS*P + 80, oy1
leg = [f'<text x="{lx}" y="{ly-62}" font-size="22" font-weight="700">Wire ends leaving the board</text>',
       f'<text x="{lx}" y="{ly-40}" font-size="13" fill="#555">Bring each wire round to the screen side; solder it there.</text>']
yy = ly
for h,n,t in off:
    leg.append(f'<circle cx="{lx+8}" cy="{yy-4}" r="6" fill="#fff" stroke="{NET[n]}" stroke-width="3.5"/>')
    leg.append(f'<text x="{lx+24}" y="{yy}" font-size="13"><tspan font-weight="700">{h}</tspan>  {t}</text>')
    yy += 21
yy += 12
leg.append(f'<text x="{lx}" y="{yy}" font-size="16" font-weight="700">On-board wires (screen side, 24 AWG)</text>'); yy+=22
for a,b,n,t in wires:
    leg.append(f'<line x1="{lx}" y1="{yy-4}" x2="{lx+18}" y2="{yy-4}" stroke="{NET[n]}" stroke-width="4"/>')
    leg.append(f'<text x="{lx+24}" y="{yy}" font-size="13"><tspan font-weight="700">{a} to {b}</tspan>  {t}</text>'); yy+=21
yy += 12
leg.append(f'<text x="{lx}" y="{yy}" font-size="16" font-weight="700">Bare buses</text>'); yy+=22
for t in ['A14-A23  5V rail','B14-B24  GND rail','B24-R24  GND bus (bottom row)']:
    leg.append(f'<text x="{lx}" y="{yy}" font-size="13">{t}</text>'); yy+=20
yy += 12
leg.append(f'<text x="{lx}" y="{yy}" font-size="16" font-weight="700">Colours</text>'); yy+=22
for k,v in NET.items():
    leg.append(f'<rect x="{lx}" y="{yy-12}" width="16" height="14" fill="{v}"/><text x="{lx+24}" y="{yy}" font-size="13">{ {"I2S":"I2S audio","JOY":"joystick","BAT":"battery sense","SD":"SD card"}.get(k,k)}</text>'); yy+=20

Wtot = lx + 360; Htot = oy1 + ROWS*P + 230
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{Wtot}" height="{Htot}" font-family="Helvetica, Arial, sans-serif">
<defs><pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="#1f4e9a" stroke-width="2"/></pattern></defs>
<rect width="100%" height="100%" fill="#fff"/>
<text x="{ox1}" y="40" font-size="26" font-weight="800">Mini MP3 v2 perfboard: 18 x 24 holes (cut your 28 x 18 board to 24 rows)</text><text x="{ox1}" y="{oy1+ROWS*P+70}" font-size="14" fill="#333">Hole names (letter + row) are for this board only, not your breadboard's 30-to-1 column numbers.</text><text x="{ox1}" y="{oy1+ROWS*P+92}" font-size="14" fill="#333">Assumed: ESP32 pin rows 0.9 in (9 holes) apart. DAC header order VIN GND LCK DIN BCK SCK (check the silkscreen; wires follow the names).</text>
{''.join(s)}
{''.join(leg)}
</svg>'''
open('/tmp/pb/perfboard.svg','w').write(svg)
print(Wtot, Htot)
