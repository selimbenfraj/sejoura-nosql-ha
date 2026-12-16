from PIL import Image,ImageDraw,ImageFont,ImageOps
from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
out=root/'docs/mockups'
data=json.loads((root/'app/catalog.json').read_text())
W,H=1440,880
INK='#172e2b'; GREEN='#235b4c'; FOREST='#183c34'; MUTED='#60736e'; CREAM='#f6f5ef'; BORDER='#dfe5df'; ACCENT='#d2edc9'; WHITE='#fff'
fontroot='/usr/share/fonts/truetype/artifacts'
def font(size,bold=False,serif=False):
    f='lora/Lora_700Bold.ttf' if serif and bold else 'lora/Lora_400Regular.ttf' if serif else 'inter/Inter_700Bold.ttf' if bold else 'inter/Inter_400Regular.ttf'
    return ImageFont.truetype(fontroot+'/'+f,size)
def init(active='Explorer',user=True,count=0):
    global im,d
    im=Image.new('RGB',(W,H),WHITE);d=ImageDraw.Draw(im)
    rr(67,20,45,45,GREEN,13);txt('s.',80,24,33,WHITE,True,True)
    txt('séjoura.',126,28,30,INK,True)
    for label,x in [('Explorer',830),('♡ Favoris',949),('Panier '+str(count),1075)]:
        txt(label,x,36,17,GREEN if label==active else INK,True)
    button('Selim · Mon compte' if user else 'Se connecter',1202,20,194,44)
    d.line((0,82,W,82),fill=BORDER,width=1)
    rr(0,83,W,29,'#fff0d9',0);txt('Mode démonstration locale · SQLite + mémoire · aucune connexion NoSQL réelle',W/2,90,13,'#835a23',anchor='mt')
def rr(x,y,w,h,fill=WHITE,r=12,outline=None,width=1):
    d.rounded_rectangle((int(x),int(y),int(x+w),int(y+h)),radius=r,fill=fill,outline=outline,width=width)
def txt(s,x,y,size=18,color=INK,bold=False,serif=False,anchor=None):
    d.text((int(x),int(y)),str(s),font=font(size,bold,serif),fill=color,anchor=anchor)
def wrapped(s,x,y,w,size=17,color=MUTED,leading=7,bold=False,serif=False):
    f=font(size,bold,serif);lines=[];current=''
    for word in s.split():
        trial=(current+' '+word).strip()
        if d.textlength(trial,font=f)>w and current:lines.append(current);current=word
        else:current=trial
    if current:lines.append(current)
    for line in lines:txt(line,x,y,size,color,bold,serif);y+=size+leading
    return y
def pic(pid,x,y,w,h,r=14):
    photo=ImageOps.fit(Image.open(root/'app/static/img'/f'{pid}.jpg').convert('RGB'),(int(w),int(h)),method=Image.Resampling.LANCZOS)
    mask=Image.new('L',photo.size,0);ImageDraw.Draw(mask).rounded_rectangle((0,0,w,h),radius=r,fill=255)
    im.paste(photo,(int(x),int(y)),mask)
def button(s,x,y,w,h=44,secondary=False):
    rr(x,y,w,h,WHITE if secondary else GREEN,9,BORDER if secondary else None,2)
    txt(s,x+w/2,y+h/2,15,GREEN if secondary else WHITE,True,anchor='mm')
def field(label,value,x,y,w,h=46):
    txt(label,x,y,14,FOREST,True);rr(x,y+24,w,h,WHITE,8,'#cdd9d0');txt(value,x+12,y+24+h/2,16,INK,anchor='lm')
def title(h,sub):
    txt(h,70,146,46,INK,False,True);txt(sub,72,211,18,MUTED)
def card(p,x,y,w,h=326,fav=False):
    rr(x,y,w,h,WHITE,16,BORDER,2)
    pic(p['property_id'],x+1,y+1,w-2,190,14)
    rr(x+w-56,y+13,42,42,WHITE,21);txt('♥' if fav else '♡',x+w-35,y+33,25,'#9e4b46' if fav else GREEN,anchor='mm')
    txt(p['city']+' · '+p['country'],x+17,y+205,13,MUTED,True)
    txt(p['title'],x+17,y+230,22,INK,True)
    txt(f"{p['rooms']} chambre(s)  ·  {p['guests']} voyageurs",x+17,y+262,14,MUTED)
    d.line((x+17,y+291,x+w-17,y+291),fill=BORDER,width=1)
    txt(str(p['price_cents']//100)+' € / nuit',x+17,y+300,17,INK,True)
    button('Voir le séjour',x+w-144,y+295,130,31,True)
def save(filename):
    d.line((70,844,1370,844),fill=BORDER,width=1)
    txt('séjoura.  •  Catalogue fictif  •  Maquette fidèle au design de l’interface (non capturée)',70,852,13,MUTED)
    im.save(out/filename,optimize=True)
# Home
init(user=False)
rr(70,142,1300,337,CREAM,22);pic('p01',752,142,618,337,22)
txt('DES SÉJOURS À VOTRE RYTHME',104,186,15,GREEN,True)
txt('Un ailleurs',105,226,60,INK,False,True);txt('qui vous ressemble.',105,300,53,INK,False,True)
wrapped('Maisons, appartements et refuges pour quelques nuits. Réservez simplement, voyagez librement.',108,386,575,18)
rr(100,438,1240,104,WHITE,16,BORDER,2)
for i,(l,v,w) in enumerate([('Pays','Tous les pays',253),('Ville','Toutes les villes',253),('Arrivée','jj/mm/aaaa',210),('Départ','jj/mm/aaaa',210)]):
    x=[120,394,666,893][i];field(l,v,x,452,w,42)
button('Rechercher',1120,476,198,42)
txt('À découvrir',70,568,32,INK,False,True);txt('Tous les logements →',1367,578,17,GREEN,True,anchor='ra')
for k,p in enumerate([data[2],data[0],data[5]]):
    x=70+k*442;rr(x,623,416,202,WHITE,14,BORDER,1);pic(p['property_id'],x+1,624,414,132,13)
    txt(p['city']+' · '+p['country'],x+14,767,12,MUTED);txt(p['title'],x+14,790,20,INK,True);txt(str(p['price_cents']//100)+' € / nuit',x+400,793,15,GREEN,True,anchor='ra')
save('01_accueil.png')
# Results
init(active='Explorer')
title('Logements disponibles','Affinez votre recherche selon vos préférences.')
rr(70,259,276,570,WHITE,14,BORDER,2);txt('Filtres',92,278,22,INK,True)
for ix,(l,v) in enumerate([('Pays','Tunisie'),('Ville','Toutes les villes'),('Arrivée','17/12/2026'),('Départ','20/12/2026'),('Chambres minimum','2'),('Prix maximum / nuit (€)','130')]):field(l,v,92,320+72*ix,232,38)
button('Rechercher',92,765,232,44)
txt('2 logement(s) · Prix par nuit croissant',376,259,16,MUTED)
card(data[0],376,296,482);card(data[3],882,296,488)
rr(376,656,994,110,CREAM,13);txt('Les dates du séjour sont prises en compte',400,678,21,INK,True)
wrapped('Les résultats proviennent du catalogue persistant ; les dates sont vérifiées à partir des nuits occupées.',400,713,900,17)
save('02_resultats.png')
# detail
init()
txt('Logements / Villa Azur',70,136,15,MUTED);txt('Villa Azur',70,171,47,INK,False,True)
txt('Sidi Bou Saïd · Tunisie',72,228,18,MUTED)
pic('p01',70,271,797,392,17)
txt('Votre logement',70,687,31,INK,False,True);txt('2 chambres · 4 voyageurs maximum',72,735,17,MUTED)
for i,chip in enumerate(['Wi-Fi','Terrasse','Cuisine','Vue mer']):
    rr(70+i*145,779,134,38,'#eef3ec',19,'#dae7d8');txt(chip,137+i*145,798,15,GREEN,anchor='mm')
rr(891,271,479,552,WHITE,17,BORDER,2)
txt('VOTRE RÉSERVATION',917,292,13,GREEN,True);txt('85,00 € / nuit',917,320,29,INK,True)
field('Date d’arrivée','17/12/2026',917,375,427);field('Date de départ','20/12/2026',917,453,427)
rr(917,535,427,117,CREAM,11);txt('85,00 € × 3 nuits',932,551,16,MUTED);txt('255,00 €',1327,551,16,INK,True,anchor='ra')
txt('Frais de service (5 %)',932,578,16,MUTED);txt('12,75 €',1327,578,16,INK,True,anchor='ra')
d.line((932,604,1329,604),fill=BORDER,width=1);txt('Total estimé',932,614,19,INK,True);txt('267,75 €',1327,614,19,INK,True,anchor='ra')
rr(917,668,427,37,'#edf7e9',8,'#cce5cb');txt('Disponible aux dates sélectionnées',931,678,14,GREEN)
button('Ajouter au panier',917,720,427,52);txt('Aucun paiement réel',917,788,14,MUTED)
save('03_reservation.png')
# cart
init(active='Panier 1',count=1)
title('Mon panier','1 séjour · Le panier expire après 2 heures sans modification.')
rr(70,263,830,276,WHITE,15,BORDER,2);pic('p01',92,286,225,172,13)
txt('Villa Azur',343,291,28,INK,True);txt('17 déc. 2026 → 20 déc. 2026',343,337,18,MUTED)
txt('3 nuits · Disponible',343,367,16,GREEN,True)
txt('267,75 €',874,299,27,INK,True,anchor='ra')
button('Retirer',755,387,118,44,True)
rr(924,263,446,340,WHITE,15,BORDER,2);txt('Récapitulatif',949,285,24,INK,True)
txt('Séjours',949,338,17,MUTED);txt('1',1347,338,17,INK,True,anchor='ra')
txt('Frais de service inclus',949,375,17,MUTED);txt('12,75 €',1347,375,17,INK,True,anchor='ra')
d.line((949,413,1347,413),fill=BORDER,width=1);txt('Total estimé',949,426,21,INK,True);txt('267,75 €',1347,426,21,INK,True,anchor='ra')
button('Confirmer la réservation',949,476,396,52);wrapped('Dates et tarifs revérifiés avant la validation. Aucun paiement réel.',949,546,390,15)
save('04_panier.png')
# favorites
init(active='♡ Favoris')
title('Mes favoris','Retrouvez les logements que vous avez enregistrés.')
card(data[0],70,270,417,fav=True);card(data[3],510,270,417,fav=True)
save('05_favoris.png')
# account
init()
title('Mon espace personnel','Bonjour, Selim. Consultez vos informations et vos séjours.')
rr(70,270,452,450,WHITE,15,BORDER,2);txt('Mes coordonnées',95,293,23,INK,True)
field('Nom complet','Selim Demo',95,342,402);field('E-mail','demo@example.test',95,425,402);field('Téléphone','+49 0000',95,508,402)
button('Enregistrer',95,597,402,46);button('Se déconnecter',95,659,402,40,True)
rr(545,270,825,450,WHITE,15,BORDER,2);txt('Historique des réservations',568,293,23,INK,True)
rr(568,343,779,298,WHITE,13,BORDER,2)
txt('Commande A3F7D019',591,366,23,INK,True);txt('15 déc. 2026',591,403,15,MUTED)
rr(1207,365,115,31,'#edf5eb',16);txt('Confirmée',1264,380,14,GREEN,True,anchor='mm')
d.line((591,438,1324,438),fill=BORDER,width=1)
txt('Villa Azur',591,455,19,INK,True);txt('17 déc. 2026 → 20 déc. 2026 · 3 nuits',591,486,16,MUTED)
txt('267,75 €',1324,481,18,INK,True,anchor='ra')
d.line((591,520,1324,520),fill=BORDER,width=1);txt('Total',591,540,21,INK,True);txt('267,75 €',1324,540,21,INK,True,anchor='ra')
button('Annuler',591,582,112,39,True)
save('06_compte.png')
# registration
init(user=False)
rr(0,112,W,H-112,CREAM,0)
rr(458,156,524,650,WHITE,23,BORDER,2)
txt('Créer un compte',490,183,36,INK,False,True);txt('×',939,190,27,MUTED)
txt('Créez votre espace Séjoura.',490,240,17,MUTED)
for i,(l,v) in enumerate([('Nom complet','Selim Demo'),('E-mail','demo@example.test'),('Téléphone (facultatif)','+49 0000'),('Mot de passe','••••••••••••')]):field(l,v,490,295+i*92,460)
button('Créer mon compte',490,669,460,49);txt('Déjà inscrit ? Se connecter',490,744,16,GREEN,True)
save('07_inscription.png')
