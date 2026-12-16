from PIL import Image,ImageDraw,ImageFont,ImageOps
from pathlib import Path
import math, textwrap, json
root=Path(__file__).resolve().parents[1]
tmp=root.parent/'tmp/video'
tmp.mkdir(parents=True,exist_ok=True)
W,H=1280,720
INK='#172e2b';GREEN='#235b4c';FOREST='#183c34';MUTED='#60736e';CREAM='#f6f5ef';BORDER='#dfe5df';ACCENT='#d2edc9';WHITE='#ffffff';ORANGE='#a75b38'
fontroot='/usr/share/fonts/truetype/artifacts'
def f(size,bold=False,serif=False):
    return ImageFont.truetype(fontroot+('/lora/Lora_400Regular.ttf' if serif else '/inter/Inter_700Bold.ttf' if bold else '/inter/Inter_400Regular.ttf'),size)
def text(s,x,y,size=26,col=INK,bold=False,serif=False,anchor=None):
    d.text((int(x),int(y)),s,font=f(size,bold,serif),fill=col,anchor=anchor)
def rr(x,y,w,h,fill=WHITE,r=15,outline=None,width=1):d.rounded_rectangle((x,y,x+w,y+h),radius=r,fill=fill,outline=outline,width=width)
def wrap(s,x,y,w,size=23,col=MUTED,bold=False,gap=8):
    current='';lines=[]
    for word in s.split():
        trial=(current+' '+word).strip()
        if d.textlength(trial,font=f(size,bold))>w and current:lines.append(current);current=word
        else:current=trial
    if current:lines.append(current)
    for line in lines:text(line,x,y,size,col,bold);y+=size+gap
    return y
def pic(path,x,y,w,h):
    image=ImageOps.fit(Image.open(path).convert('RGB'),(w,h),method=Image.Resampling.LANCZOS)
    mask=Image.new('L',(w,h),0);ImageDraw.Draw(mask).rounded_rectangle((0,0,w,h),radius=15,fill=255)
    im.paste(image,(x,y),mask)
def diagram_box(x,y,w,h,title,body,fill=CREAM):
    rr(x,y,w,h,fill,16,BORDER,2)
    text(title,x+w/2,y+22,25,GREEN,True,anchor='mt')
    for i,line in enumerate(body):text(line,x+w/2,y+60+i*26,18,INK,anchor='mt')
def arrow(x1,y1,x2,y2):
    d.line((x1,y1,x2,y2),fill=GREEN,width=4)
    a=math.atan2(y2-y1,x2-x1)
    pts=[(x2,y2),(x2-15*math.cos(a-.5),y2-15*math.sin(a-.5)),(x2-15*math.cos(a+.5),y2-15*math.sin(a+.5))]
    d.polygon(pts,fill=GREEN)
def scene(n,section,title,caption):
    global im,d
    im=Image.new('RGB',(W,H),WHITE);d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,9),fill=FOREST)
    rr(47,30,44,44,GREEN,13);text('s.',68,50,31,WHITE,True,True,'mm');text('séjoura.',104,34,32,INK,True)
    text(section.upper(),1232,40,17,GREEN,True,anchor='ra')
    text(title,48,100,43,INK,False,True)
    # Caption as a concise visual synopsis (not a verbatim transcript).
    rr(47,608,1186,76,FOREST,12)
    wrap(caption,67,626,1146,20,WHITE)
    d.line((47,701,1233,701),fill=BORDER,width=3)
    d.line((47,701,47+1186*n/8,701),fill=GREEN,width=4)
    text(f'{n}/8',1231,681,14,MUTED,anchor='ra')
def save(n,narration):
    im.save(tmp/f'scene{n:02}.png')
    (tmp/f'scene{n:02}.txt').write_text(narration)
# 1 title
scene(1,'Projet NoSQL','Une plateforme de réservation','Objectif : rechercher, sélectionner, réserver et retrouver ses séjours, avec deux bases complémentaires.')
pic(root/'app/static/img/p01.jpg',740,178,492,410)
rr(48,178,664,410,CREAM,18)
text('Séjoura',75,215,58,INK,False,True)
wrap('Location de maisons à la journée',76,296,575,34,INK,True,12)
wrap('Apache Cassandra pour la persistance. Redis pour les données temporaires à faible latence.',76,395,560,26,MUTED,False,9)
text('Catalogue fictif  •  Aucun paiement réel',77,537,18,GREEN,True)
save(1,"Welcome to Sejoura, a student project for short stay property rentals. A visitor can search a catalog, create an account, choose dates, add a stay to a cart, and confirm a reservation. The technical objective is to combine two complementary databases: Apache Cassandra for durable data, and Redis for temporary, low latency access. The catalog is fictional and no real payment takes place.")
# 2
scene(2,'Architecture','Deux bases, une API','L’API coordonne toutes les opérations. Cassandra est la source de vérité ; Redis accélère les accès.')
diagram_box(431,177,418,103,'Interface web',['HTML • CSS • JavaScript'],WHITE)
arrow(640,280,640,311)
diagram_box(399,310,482,103,'API / service métier',['Python • JSON • validation • contrôle'],ACCENT)
arrow(520,413,332,449);arrow(760,413,948,449)
diagram_box(48,449,568,136,'Cassandra',['Utilisateurs, catalogue, commandes','Lignes, nuits occupées, favoris'])
diagram_box(664,449,568,136,'Redis',['Sessions, panier, cache','File de notifications'])
save(2,"The browser calls a single Python API using JSON. This API manages authentication, search, price calculations, and reservations. Cassandra is the source of truth for users, properties, reservation lines, occupied dates, and favorites. Redis stores short lived sessions, active carts, cached property details, availability hints, and a notification queue. The business logic uses the same interface in both execution modes.")
# 3
scene(3,'Cassandra','Modéliser selon les requêtes','Partition : property_id ; clustering : stay_date. Une ligne absente signifie une nuit disponible.')
rr(48,184,610,400,CREAM,16)
text('availability_by_property',71,207,26,GREEN,True)
text('property_id',76,263,19,INK,True);text('stay_date',278,263,19,INK,True);text('reservation_id',472,263,19,INK,True)
for i,(date,val) in enumerate([('17/12','Commande A'),('18/12','Commande A'),('19/12','Commande A'),('20/12','Libre')]):
 y=301+i*55;rr(67,y,570,46,WHITE if i%2 else '#e8eee6',7);text('p01',78,y+10,20,INK);text(date,282,y+10,20,INK);text(val,472,y+10,19,GREEN,True)
rr(686,184,546,400,WHITE,16,BORDER,2)
text('Tables orientées requêtes',710,209,24,GREEN,True)
for i,(t,b) in enumerate([('users_by_email','Connexion → user_id'),('properties_by_country','Pays + prix'),('reservations_by_user','Historique trié'),('reservation_lines','Détails d’une commande')]):
 y=267+i*74;text(t,710,y,22,INK,True);text(b,712,y+29,18,MUTED)
save(3,"Cassandra is modeled around queries rather than joins. We look up an account by email, properties by country or location and price, and reservations by user and creation date. For availability, the partition key is property I D and the clustering key is stay date. A row represents an occupied night. A stay from the seventeenth to the twentieth occupies three nights; the departure day is not occupied. This layout supports efficient range reads.")
# 4 redis
scene(4,'Redis','Des données à durée de vie limitée','Les réservations confirmées restent en Cassandra, même si les clés Redis expirent ou sont perdues.')
for i,(label,key,ttl,detail) in enumerate([('Session','session:<token>','30 min','Jeton opaque + utilisateur'),('Panier','cart:<user_id>','2 h','Sélection avant confirmation'),('Annonce','property:<id>','5 min','Cache-aside'),('Disponibilité','availability:<id>:…','60 s','Indice, pas source de vérité')]):
 y=183+i*85;rr(48,y,1184,75,CREAM if i%2==0 else WHITE,12,BORDER,1)
 text(label,69,y+13,23,INK,True);text(key,294,y+13,21,GREEN,True)
 text(detail,295,y+43,17,MUTED);rr(1050,y+13,156,49,ACCENT,12);text(ttl,1128,y+37,23,GREEN,True,anchor='mm')
rr(48,531,1184,55,WHITE,12,BORDER,1);text('notifications:queue',68,546,20,GREEN,True);text('RPUSH → LPOP → log de confirmation (simulation)',410,546,21,INK)
save(4,"Redis improves response time without replacing Cassandra. Sessions last thirty minutes. An active cart expires two hours after its last modification. Property details are cached for five minutes and availability hints for sixty seconds. In cache aside, the API reads Redis first, and fetches Cassandra on a cache miss. Confirmed orders are not stored only in Redis. A Redis list buffers notification events, consumed by a demonstration worker that logs rather than sends email.")
# 5
scene(5,'Parcours','De la recherche au devis','Exemple : Villa Azur, 3 nuits à 85 € + 5 % de frais = 267,75 €. Le prix est recalculé côté serveur.')
pic(root/'docs/mockups/02_resultats.png',48,184,566,346)
pic(root/'docs/mockups/03_reservation.png',666,184,566,346)
text('1. Recherche et filtres',48,550,22,GREEN,True)
text('2. Détail et devis',666,550,22,GREEN,True)
arrow(619,355,661,355)
save(5,"The user selects Tunisia, optionally chooses a city, a price range, bedrooms, and travel dates. The search result comes from Cassandra query tables, with availability checked through the application. On the property page, the user chooses the stay dates. For Villa Azur, three nights at eighty five euros cost two hundred fifty five euros. The five percent service fee is twelve euros and seventy five cents, giving a total of two hundred sixty seven euros and seventy five cents. The server calculates the price.")
# 6
scene(6,'Réservation','Vérifier puis confirmer','Si une nuit est déjà prise, la commande échoue ; les nuits de cette commande sont libérées conditionnellement.')
steps=[('1','Panier','Redis : sélection'),('2','Validation','Prix + dates'),('3','En attente','Cassandra : ordre'),('4','LWT','IF NOT EXISTS'),('5','Confirmée','Vider le panier')]
for i,(n,title,desc) in enumerate(steps):
 x=48+i*239;rr(x,188,216,116,ACCENT if i==4 else CREAM,14,BORDER,1);text(n,x+17,200,19,GREEN,True);text(title,x+108,236,22,INK,True,anchor='mm');text(desc,x+108,275,16,MUTED,anchor='mm')
 if i<4:arrow(x+216,247,x+238,247)
rr(48,332,1184,245,CREAM,16)
text('Concurrence : un seul gagnant',69,350,28,GREEN,True)
diagram_box(75,406,294,96,'Commande A',['mêmes dates'],WHITE);diagram_box(492,406,294,96,'LWT Cassandra',['partition p01'],ACCENT);diagram_box(910,406,294,96,'Commande B',['mêmes dates'],WHITE)
arrow(369,455,492,455);arrow(910,455,786,455)
text('201 Confirmée',81,522,20,GREEN,True);text('409 Conflit',1187,522,20,ORANGE,True,anchor='ra')
save(6,"Adding a stay to a cart does not lock the nights. At confirmation, the API checks the dates directly in Cassandra without trusting a cached hint. It writes a pending reservation and its lines, then claims every night using a conditional lightweight transaction within a property partition. Two competing orders cannot both claim the same night. If a later property fails, the saga compensates by releasing only claims owned by that order. A successful order becomes confirmed and the cart is cleared. Reusing the same attempt identifier avoids duplicating a confirmed reservation.")
# 7 HA
scene(7,'Haute disponibilité','Tolérer la panne d’un nœud','RF=3, QUORUM=2 ; Redis et Sentinels utilisent des IP fixes sur un réseau privé. Interruption possible.')
rr(48,184,1184,194,CREAM,16)
text('Cassandra  •  NetworkTopologyStrategy',72,203,26,GREEN,True)
for i,n in enumerate(['Nœud 1 — UN','Nœud 2 — UN','Nœud 3 — panne']):
 x=74+i*384;rr(x,264,346,80,WHITE,12,ORANGE if i==2 else GREEN,2);text(n,x+173,304,22,ORANGE if i==2 else GREEN,True,anchor='mm')
rr(48,400,1184,190,CREAM,16)
text('Redis  •  Réplication et Sentinel',72,419,26,GREEN,True)
diagram_box(74,462,295,99,'Primaire',['172.30.50.11'],WHITE);diagram_box(911,462,295,99,'Réplica',['172.30.50.12'],WHITE)
arrow(369,512,911,512);text('réplication asynchrone',640,475,19,MUTED,anchor='mt');text('3 Sentinels (.21, .22, .23) / quorum 2',640,534,20,GREEN,True,anchor='mt')
save(7,"The high availability Docker profile defines three Cassandra nodes, with replication factor three in one data center. A quorum is two replicas, so a single node outage can be tolerated for quorum operations. Lightweight transactions also use serial consistency. Redis has a primary and a replica monitored by three Sentinels, with detection quorum two. If the primary fails, Sentinel can promote a replica and the client discovers the new primary. Replication is asynchronous, so recent cart or session updates may be lost. The first real failover attempt timed out after repeated DNS resolution failures and Sentinel tilt mode. The correction isolates Redis on a dedicated network using numeric stable addresses. The migration keeps the Cassandra network and volumes intact. A new real failover test is required.")
# 8 tests (final project)
scene(8,'Validation et remise','Validation du projet','RF=1 et RF=3 : contrôles NoSQL réussis. Pannes Cassandra et Sentinel réussies. Promotion Redis à revalider.')
rr(48,180,1184,400,CREAM,16)
text('6/6',78,202,75,GREEN,True);text('contrôles réels NoSQL réussis',315,219,28,INK,True)
text('API • 12 tables • LWT • TTL • réservation • annulation',315,261,21,MUTED)
d.line((74,315,1206,315),fill=BORDER,width=2)
text('34/34',78,339,62,GREEN,True);text('tests locaux réussis',315,345,28,INK,True)
text('Reprise durable : table reservation_work + worker automatique',315,389,20,MUTED)
d.line((74,444,1206,444),fill=BORDER,width=2)
text('HA : promotion Redis corrigée, à revalider',76,465,26,ORANGE,True)
text('upgrade_ha.py puis ha_drill.py',76,506,22,INK)
text('Rapport • code ZIP • capsule MP4',1204,551,18,MUTED,anchor='ra')
save(8,"The latest Docker console supplied by the student reports six successful real NoSQL controls, including twelve Cassandra tables, concurrent conditional claims, Redis expiration, reservation confirmation and cancellation. Thirty four local tests passed, including simulated high availability scenarios, configuration migration and regression tests. HTTP smoke and JavaScript integration checks passed in demo mode. An operational work table called reservation work supports automatic recovery of interrupted reservations. The Cassandra node outage and single Sentinel outage passed in the real RF three console. Redis automatic promotion failed before the correction. Run the migration and high availability drill on Docker Desktop; only an actual H A validation pass confirms this last requirement. The package includes source code, a written report and interface mockups. Upload this capsule to an approved platform and include its link with the report. Thank you.")
