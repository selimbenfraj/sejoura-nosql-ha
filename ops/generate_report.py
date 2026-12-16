from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor,Color,white
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from PIL import Image
from pathlib import Path
import math
BASE=Path(__file__).resolve().parents[2]
root=BASE/'Sejoura';out=BASE/'output/pdf'
out.mkdir(parents=True,exist_ok=True)
fonts='/usr/share/fonts/truetype/artifacts'
for name,file in [('Inter','inter/Inter_400Regular.ttf'),('InterB','inter/Inter_700Bold.ttf'),('Lora','lora/Lora_400Regular.ttf'),('Mono','dm-mono/DMMono_400Regular.ttf')]:
    p=Path(fonts)/file
    if not p.exists():p=Path('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf')
    pdfmetrics.registerFont(TTFont(name,str(p)))
W,H=A4;M=40;CW=W-2*M
INK='#172e2b';GREEN='#235b4c';FOREST='#183c34';MUTED='#60736e';CREAM='#f6f5ef';BORDER='#dfe5df';ACCENT='#d2edc9';BLUE='#416575';ORANGE='#a75b38';RED='#944d3c'
def color(s):return HexColor(s)
def ytop(y):return H-y
def rect(x,y,w,h,fill=CREAM,stroke=None,r=8):
    c.setFillColor(color(fill));c.setStrokeColor(color(stroke or fill));c.roundRect(x,ytop(y+h),w,h,r,fill=1,stroke=1 if stroke else 0)
def line(x1,y1,x2,y2,stroke=BORDER,width=1):
    c.setStrokeColor(color(stroke));c.setLineWidth(width);c.line(x1,ytop(y1),x2,ytop(y2))
def text(s,x,y,size=10,font='Inter',fill=INK,align='left'):
    c.setFillColor(color(fill));c.setFont(font,size)
    if align=='right':c.drawRightString(x,ytop(y+size),s)
    elif align=='center':c.drawCentredString(x,ytop(y+size),s)
    else:c.drawString(x,ytop(y+size),s)
def wrap(s,width,size,font):
    lines=[]
    for paragraph in s.split('\n'):
        current=''
        for word in paragraph.split():
            trial=(current+' '+word).strip()
            if pdfmetrics.stringWidth(trial,font,size)>width and current:
                lines.append(current);current=word
            else: current=trial
        lines.append(current)
    return lines
def para(s,x,y,w=CW,size=10.4,font='Inter',fill=INK,leading=None):
    leading=leading or size*1.48
    for v in wrap(s,w,size,font):text(v,x,y,size,font,fill);y+=leading
    return y
def bullet(s,x,y,w=CW,size=10.2):
    text('•',x,y,size,'InterB',GREEN);return para(s,x+14,y,w-14,size)+4
def heading(s,x,y,w=CW):return para(s,x,y,w,15,'InterB',GREEN,20)+7
def small_label(s,x,y):text(s.upper(),x,y,9,'InterB',GREEN)
def header(n,section,title,subtitle=''):
    c.setFillColor(color(FOREST));c.rect(0,H-8,W,8,fill=1,stroke=0)
    small_label('SÉJOURA  /  '+section,M,28)
    text('Dossier NoSQL',W-M,28,9,'Inter',MUTED,'right')
    yy=para(title,M,48,CW,25,'Lora',INK,29)+8
    if subtitle:yy=para(subtitle,M,yy,CW,10,'Inter',MUTED,15)+12
    else:yy+=12
    line(M,yy,W-M,yy)
    return yy+17
def finish(n):
    line(M,H-43,W-M,H-43)
    text('Séjoura  •  Cahier des charges DSIA-5  •  16 décembre 2026',M,H-34,8,'Inter',MUTED)
    text(f'{n:02}',W-M,H-35,9,'InterB',GREEN,'right');c.showPage()
def photo(path,x,y,w,h,crop=False):
    im=Image.open(path).convert('RGB')
    if crop:
        from PIL import ImageOps
        im=ImageOps.fit(im,(int(w*3),int(h*3)))
    c.drawImage(ImageReader(im),x,ytop(y+h),w,h,mask='auto')
def card(x,y,w,h,title,body,fill=CREAM):
    rect(x,y,w,h,fill);text(title,x+13,y+12,12,'InterB',GREEN);para(body,x+13,y+34,w-26,9.7)
def note(s,y,fill=CREAM):
    lines=wrap(s,CW-26,9.5,'Inter');h=20+len(lines)*14
    rect(M,y,CW,h,fill);para(s,M+13,y+10,CW-26,9.5,'Inter',INK,14);return y+h+12
def table(headers,rows,widths,y,fs=9.0):
    x=M; hh=30;rect(M,y,CW,hh,FOREST,r=3)
    for i,(h,w) in enumerate(zip(headers,widths)):
        para(h,x+7,y+7,w-14,fs,'InterB','#ffffff',11);x+=w
    y+=hh
    for j,row in enumerate(rows):
        lns=[wrap(str(v),w-14,fs,'Inter') for v,w in zip(row,widths)]
        height=max(26,max(len(z) for z in lns)*12+12)
        rect(M,y,CW,height,WHITE if j%2 else '#f1f5ef',r=1)
        x=M
        for values,w in zip(lns,widths):
            for i,v in enumerate(values):text(v,x+7,y+6+i*12,fs,'Inter',INK)
            x+=w
        line(M,y+height,W-M,y+height,BORDER,.5)
        y+=height
    return y+13
WHITE='#ffffff'
def arrow(x1,y1,x2,y2,stroke=GREEN):
    line(x1,y1,x2,y2,stroke,1.7)
    a=math.atan2(y2-y1,x2-x1)
    for d in (-.6,.6):line(x2,y2,x2-9*math.cos(a+d),y2-9*math.sin(a+d),stroke,1.7)
def box(x,y,w,h,title,desc,fill=CREAM):
    rect(x,y,w,h,fill,GREEN if fill==WHITE else None,8);text(title,x+w/2,y+11,11,'InterB',GREEN,'center')
    for i,s in enumerate(wrap(desc,w-16,9,'Inter')):text(s,x+w/2,y+29+i*12,9,'Inter',INK,'center')
def code(s,y,size=8.5):
    ls=s.splitlines();h=18+len(ls)*12
    rect(M,y,CW,h,'#203a33',r=6)
    for i,l in enumerate(ls):text(l,M+12,y+9+i*12,size,'Mono','#e8f4e4')
    return y+h+13
def mock(name,y,title,desc):
    path=root/'docs/mockups'/name
    # maintain native aspect ratio
    ww=CW;hh=ww*880/1440
    photo(path,M,y,ww,hh);rect(M,y+hh,CW,38,CREAM,r=4)
    text(title,M+9,y+hh+4,10,'InterB',GREEN);para(desc,M+9,y+hh+17,CW-18,8.5,'Inter',INK,10)
    return y+hh+47
def mockhalf(name,y,title,desc):
    ww=390;hh=ww*880/1440;xx=(W-ww)/2
    photo(root/'docs/mockups'/name,xx,y,ww,hh)
    text(title,M,y+hh+4,11,'InterB',GREEN);yy=para(desc,M,y+hh+20,CW,9.3,'Inter',INK,13)
    return yy+15
c=canvas.Canvas(str(out/'Sejoura_Rapport_Final.pdf'),pagesize=A4)
c.setTitle('Séjoura — Dossier de conception NoSQL');c.setAuthor('Dossier de projet étudiant')
# 1 cover
c.setFillColor(color(FOREST));c.rect(0,0,W,H,fill=1,stroke=0)
photo(root/'app/static/img/p01.jpg',0,0,W,330,True)
rect(M,302,132,34,ACCENT,r=10);text('PROJET NOSQL',M+13,311,12,'InterB',FOREST)
text('séjoura.',M,368,58,'Lora','#ffffff')
text('Plateforme de location',M,449,25,'InterB','#ffffff')
text('de maisons à la journée',M,482,25,'InterB','#ffffff')
para('Conception, architecture distribuée, parcours fonctionnel et plan de validation.',M,543,CW,14,'Inter','#d2edc9',20)
line(M,620,W-M,620,'#7aa194')
text('CASSANDRA',M,645,16,'InterB','#ffffff');text('Persistance distribuée',M,669,11,'Inter','#d2edc9')
text('REDIS',W/2+8,645,16,'InterB','#ffffff');text('Sessions, panier, cache',W/2+8,669,11,'Inter','#d2edc9')
text('Selim Ben Fraj  |  ING 5 DSIAE',M,749,10,'Inter','#ffffff')
text('16 décembre 2026',M,769,10,'Inter','#d2edc9')
text('Catalogue et images illustratifs',W-M,769,8,'Inter','#d2edc9','right')
c.showPage()
# 2
y=header(2,'Périmètre','Le projet et ses objectifs','Répondre au cahier des charges par un parcours de réservation complet.')
y=para("Séjoura est une plateforme pédagogique de location à la journée. L'utilisateur cherche un logement, consulte ses équipements et son tarif, choisit ses dates, gère une sélection et confirme une réservation. Les données durables sont séparées des données temporaires afin d'exploiter les qualités complémentaires de Cassandra et de Redis.",M,y,CW,11)+15
card(M,y, (CW-12)/2,100,'Objectif fonctionnel','Un parcours utilisable, de la création de compte à la consultation et à l’annulation de la réservation.')
card(M+(CW+12)/2,y,(CW-12)/2,100,'Objectif technique','Modéliser selon les requêtes, gérer les TTL et concevoir une configuration de haute disponibilité.')
y+=118
y=heading('Couverture du cahier des charges',M,y)
y=table(['Exigence','Implémentation','Vérification'],[
('Comptes et profil','Inscription, connexion, modification, historique','Tests locaux'),
('Annonces et filtres','Pays, ville, chambres, voyageurs, prix, dates ; détail','Tests HTTP démo'),
('Réservation','Devis, panier, confirmation, statuts, annulation','Tests HTTP démo'),
('Favoris / panier','Favoris persistants ; panier temporaire, total et nombre','Tests HTTP démo'),
('Cassandra + Redis','Adaptateurs réels, 12 tables CQL, TTL, queue','6 contrôles réels RF=1 et RF=3 réussis (console utilisateur)'),
('Haute disponibilité','3 Cassandra, primaire/réplica Redis, 3 Sentinels','Cassandra et Sentinel : PASS ; promotion Redis à revalider'),
('Interfaces / livrables','Maquettes, rapport et capsule vidéo','Livrés')],[133,225,157],y,8.8)
y=note('Choix pédagogiques : six annonces fictives, images générées, monnaie EUR, frais de service de 5 %, sans transaction financière ni e-mail externe.',y)
finish(2)
# 3
y=header(3,'Architecture','Deux moteurs, une seule API','Même code métier et interface dans les deux profils d’exécution.')
box(M+145,y,225,64,'NAVIGATEUR','HTML • CSS • JavaScript / API JSON',WHITE)
arrow(W/2,y+64,W/2,y+88)
box(M+117,y+88,281,84,'API SÉJOURA','Python • Auth • Recherche • Devis • Saga de commande',ACCENT)
arrow(W/2-70,y+172,M+110,y+205);arrow(W/2+70,y+172,W-M-110,y+205)
box(M,y+205,243,108,'APACHE CASSANDRA','Source de vérité : comptes, propriétés, dates occupées, commandes, lignes, favoris',CREAM)
box(W-M-243,y+205,243,108,'REDIS','Sessions + panier + cache de détail/disponibilité + file de notifications',CREAM)
y+=330
y=heading('Flux de données',M,y)
for s in [
'Recherche : le serveur lit les projections Cassandra par prix et localisation, puis applique les autres filtres. Redis peut mémoriser les disponibilités à 60 s.',
'Détail : cache-aside Redis (GET). En cas de miss, SELECT Cassandra puis SET avec TTL de 300 s.',
'Session / panier : jeton opaque et contenu provisoire dans Redis. Le compte et les favoris restent en Cassandra.',
'Validation : relecture Cassandra sans cache de disponibilité, prix recalculé côté API, création de la commande et options LWT. Notification ajoutée à Redis après confirmation.'
]:y=bullet(s,M,y)
y=note('Mode hors ligne distinct : SQLite remplace Cassandra uniquement pour la démo ; MemoryCache simule les TTL Redis. La barre d’état indique toujours le mode.',y)
finish(3)
# 4
y=header(4,'Modèle Cassandra','La modélisation part des lectures','Clé de partition (PKp) et clés de clustering (CK). Liens logiques, pas de clés étrangères.')
rows=[
('users','user_id','—','Profil et hash'),
('users_by_email','email','—','Identifiant pour login'),
('properties','property_id','—','Fiche annonce'),
('catalog_by_bucket','bucket','price_cents, property_id','Catalogue global'),
('properties_by_country','country','price_cents, property_id','Pays + prix'),
('properties_by_location','(country, city)','price_cents, property_id','Lieu + prix'),
('reservations','reservation_id','—','Commande, statut, total'),
('reservations_by_user','user_id','created_at DESC, reservation_id','Historique ordonné'),
('reservation_lines','reservation_id','line_id','Détails d’une commande'),
('availability_by_property','property_id','stay_date','Nuits occupées'),
('favorites_by_user','user_id','property_id','Favoris'),
('reservation_work','bucket','reservation_id','Reprise automatique')]
y=table(['Table CQL','PKp','CK','Lecture'],rows,[151,105,143,116],y,8.0)
y=heading('Relations logiques',M,y)
box(M,y,145,54,'USERS','user_id',WHITE);box(M+185,y,145,54,'RESERVATIONS','reservation_id',WHITE);box(M+370,y,145,54,'LINES','reservation_id',WHITE)
arrow(M+145,y+26,M+185,y+26);arrow(M+330,y+26,M+370,y+26)
box(M,y+77,145,54,'FAVORITES','user_id + property_id',CREAM);box(M+185,y+77,145,54,'PROPERTIES','property_id',WHITE);box(M+370,y+77,145,54,'AVAILABILITY','property_id + stay_date',CREAM)
arrow(M+73,y+54,M+73,y+77);arrow(M+145,y+104,M+185,y+104);arrow(M+330,y+104,M+370,y+104);arrow(M+441,y+54,M+330,y+77)
y+=145
y=para('Les propriétés et utilisateurs sont référencés par leurs identifiants. Les projections du catalogue et de l’historique évitent les jointures. Les partitions du catalogue mondial sont réparties sur huit buckets par hachage du property_id.',M,y,CW,9.5)
finish(4)
# 5
y=header(5,'Cassandra','Requêtes et clés adaptées','Les lectures de production évitent ALLOW FILTERING et ne font pas de jointures.')
y=heading('Recherche par pays et prix',M,y)
y=code('CREATE TABLE properties_by_country (\n  country text, price_cents int, property_id text,\n  PRIMARY KEY (country, price_cents, property_id)\n);\nSELECT property_id FROM properties_by_country\nWHERE country = \'Tunisie\'\n  AND price_cents >= 7000 AND price_cents <= 13000;',y)
y=para('La partition est le pays. Le clustering par prix permet une lecture bornée (70 à 130 EUR). Le serveur charge les fiches par property_id puis filtre les chambres, la capacité et les dates. Pour un pays et une ville, la clé de partition est composite (country, city).',M,y,CW,10)+14
y=heading('Disponibilité : dates semi-ouvertes',M,y)
y=code("SELECT stay_date FROM availability_by_property\nWHERE property_id = 'p01'\n  AND stay_date >= '2026-12-17'\n  AND stay_date < '2026-12-20' LIMIT 1;",y)
y=para('Une réservation du 17 au 20 occupe les nuits des 17, 18 et 19. Le 20 est libre pour un autre séjour. L’absence de ligne indique une nuit disponible. Le calendrier contient seulement les nuits occupées.',M,y,CW,10)+10
y=heading('Autres accès',M,y)
y=table(['Lecture','Accès'],[
('Connexion','users_by_email[email] → users[user_id]'),
('Historique','reservations_by_user[user_id], puis réservation et lignes'),
('Favoris','favorites_by_user[user_id] → properties[property_id]'),
('Fiche','properties[property_id] ou cache Redis')],[145,370],y,9)
y=note('Limites : catalogue de taille pédagogique ; en production, pagination, buckets temporels, projections adaptées au trafic et maintenance des nuits historiques.',y)
finish(5)
# 6
y=header(6,'Redis','Les données à courte durée de vie','Redis complète Cassandra ; les commandes confirmées ne dépendent jamais du cache.')
y=table(['Clé','Type / contenu','TTL / politique'],[
('session:<token>','String JSON : identifiant et profil public','1 800 s (30 min)'),
('cart:<user_id>','String JSON : items, logement, arrivée/départ','7 200 s (2 h depuis modification)'),
('property:<id>','String JSON : détail complet annonce','300 s (5 min)'),
('availability:<id>:<début>:<fin>','String JSON : booléen disponible','60 s, invalidation après claim/libération'),
('notifications:queue','List : évènements de confirmation','Pas de TTL ; LPOP du worker')],[172,185,158],y,8.8)
y=heading('Cache-aside : détail d’une annonce',M,y)
box(M,y,150,62,'1. GET','property:p01',WHITE);box(M+182,y,150,62,'2. MISS','SELECT Cassandra',CREAM);box(M+364,y,150,62,'3. SET EX','300 secondes',ACCENT)
arrow(M+150,y+31,M+182,y+31);arrow(M+332,y+31,M+364,y+31)
y+=77
y=bullet('Sur un hit, le serveur retourne la valeur Redis. En cas d’indisponibilité du cache public, le serveur relit Cassandra.',M,y)
y=bullet('Le panier stocke les références et dates ; les articles achetés sont supprimés après confirmation, ou expirent après 2 h.',M,y)
y=bullet('La session utilise un jeton généré aléatoirement. À expiration, le client doit se reconnecter ; aucun mot de passe n’est placé dans Redis.',M,y)
y=heading('Commandes pour l’évaluation',M,y+4)
y=code('SCAN 0 MATCH cart:* COUNT 100\nTTL cart:<user_id>\nTTL property:p01\nLLEN notifications:queue',y)
y=note('File : Lua atomique (marqueur de déduplication, TTL 7 jours + RPUSH), puis LPOP et journalisation. Simulation best-effort, sans SMTP.',y)
finish(6)
# 7
y=header(7,'Réservation','De la sélection à la confirmation','Cassandra arbitre les dates définitivement ; le panier n’est pas un verrou.')
steps=[('1','Calculer le devis','Prix/nuit × nuits + frais de service (5 %).'),('2','Validation serveur','Contrôler dates, recalcule et disponibilité sans cache.'),('3','Créer EN_ATTENTE','Inscrire reservation_work ; écrire commande, lignes et historique.'),('4','Revendiquer les nuits','LWT IF NOT EXISTS sur la partition du logement.'),('5','Finaliser','CONFIRMEE, retirer articles achetés, notifier ; ou compenser et ANNULEE.')]
for i,(n,t,b) in enumerate(steps):
    rect(M,y,CW,52,CREAM,r=6);rect(M+10,y+11,31,31,GREEN,r=8);text(n,M+25.5,y+18,12,'InterB','#ffffff','center')
    text(t,M+51,y+7,11,'InterB',INK);para(b,M+51,y+25,CW-62,9.5,'Inter',MUTED);y+=58
y+=5
y=heading('Exemple : Villa Azur, 3 nuits',M,y)
rect(M,y,CW,78,ACCENT)
for x,t,s in [(M+16,'255,00 €','85 € × 3'),(M+184,'12,75 €','Frais 5 %'),(M+352,'267,75 €','Total')]:
    text(t,x,y+12,20,'InterB',FOREST);text(s,x,y+45,10,'Inter',GREEN)
y+=92
y=heading('Double réservation et saga',M,y)
y=para('Le batch conditionnel LWT porte sur une seule partition property_id et insère toutes les nuits du séjour si elles sont encore libres. Si une autre propriété échoue, l’API libère uniquement les nuits revendiquées par la commande en cours. Les statuts sont EN_ATTENTE, CONFIRMEE, ANNULEE et TERMINEE (après le dernier départ). La même clé de tentative évite une nouvelle commande en cas de réponse interrompue.',M,y,CW,10)
y=note('La saga n’est pas une transaction ACID globale. Le worker lit reservation_work toutes les 30 s ; après 120 s, il reprend les commandes interrompues, compense les échecs ou finalise les commandes confirmées. Une seule API est supposée.',y+10)
finish(7)
# 8
y=header(8,'Disponibilité','Haute disponibilité et reprise','Profil HA distinct du profil léger : 3 nœuds Cassandra et réplication Redis avec Sentinel.')
rect(M,y,CW,143,CREAM)
text('CASSANDRA  •  RF = 3  /  QUORUM = 2',M+15,y+12,11,'InterB',GREEN)
for i,(t,b) in enumerate([('Nœud 1','UN'),('Nœud 2','UN'),('Nœud 3','Panne')]):
    x=M+20+i*164;rect(x,y+47,145,62,WHITE,ORANGE if i==2 else GREEN,7);text(t,x+72.5,y+57,12,'InterB',INK,'center');text(b,x+72.5,y+81,10,'Inter',ORANGE if i==2 else GREEN,'center')
text('2 répliques disponibles → quorum possible',M+15,y+119,9,'Inter',MUTED)
y+=155
rect(M,y,CW,141,CREAM)
text('REDIS  •  RÉPLICA + 3 SENTINELS  /  QUORUM = 2',M+15,y+11,11,'InterB',GREEN)
box(M+18,y+42,155,56,'Primaire','172.30.50.11',WHITE);box(M+342,y+42,155,56,'Réplica','172.30.50.12',WHITE)
arrow(M+173,y+70,M+342,y+70);text('réplication async.',M+257,y+46,9,'Inter',MUTED,'center')
text('Sentinels : 172.30.50.21 / .22 / .23',M+257,y+111,10,'InterB',GREEN,'center')
y+=153
y=table(['Panne','Comportement / mesure'],[
('1 Cassandra sur 3','QUORUM=2 ; les deux répliques restantes peuvent répondre. LWT utilise SERIAL.'),
('Primaire Redis','Sentinel détecte et promeut un réplica. Client redécouvre le primaire. Interruption / perte récente possibles.'),
('Panier ou session perdue','Reconnexion puis reconstruction du panier à partir des annonces et favoris Cassandra.'),
('Cache indisponible','Lecture publique de Cassandra ; les actions privées échouent proprement en attendant Redis.')],[135,380],y,8.8)
y=note('Console RF=3 : Cassandra et panne d’un Sentinel validées ; promotion Redis échouée (DNS/TILT). Correctif : réseau Redis privé à IP fixes, configuration migrée. Revalidation réelle requise. Un seul hôte et une seule API restent des points de défaillance.',y)
finish(8)
# 9-11 graphical screens
y=header(9,'Interfaces','Accueil et résultats','Maquettes de conception : représentation fidèle de l’interface, pas de captures d’écran.')
y=mockhalf('01_accueil.png',y,'01. Accueil / moteur de recherche','But : lancer une recherche par pays, ville et dates. Sources : catalogue Cassandra ; disponibilités mises en cache par Redis.')
y=mockhalf('02_resultats.png',y,'02. Résultats / filtres','But : préciser le lieu, les chambres, les voyageurs, le prix et les dates. Sources : projections de catalogue Cassandra, cache de disponibilité Redis.')
finish(9)
y=header(10,'Interfaces','Réservation et panier','Maquettes de conception : les règles métier sont partagées par tous les modes.')
y=mockhalf('03_reservation.png',y,'03. Détail et formulaire de réservation','But : choisir le séjour et obtenir un devis. Sources : détail Redis ou Cassandra, prix Cassandra, disponibilité indicative Redis. La validation relit Cassandra.')
y=mockhalf('04_panier.png',y,'04. Panier / confirmation','But : contrôler les lignes, le montant et retirer/confirmer. Sources : items Redis, prix Cassandra et total calculé par l’API.')
finish(10)
y=header(11,'Interfaces','Favoris et espace personnel','Maquettes de conception : fonctionnalités liées au compte de l’utilisateur.')
y=mockhalf('05_favoris.png',y,'05. Favoris','But : garder les annonces préférées. Source : favorites_by_user dans Cassandra, détails des propriétés éventuellement mis en cache.')
y=mockhalf('06_compte.png',y,'06. Profil et historique','But : mettre à jour les coordonnées, consulter les commandes et annuler un séjour futur. Sources : users, reservations_by_user, reservations et reservation_lines. La session provient de Redis.')
finish(11)
# 12
y=header(12,'Validation','Résultats réels et tests locaux','Données observées : sortie Docker fournie par l’utilisateur, 16 décembre 2026.')
rect(M,y,CW,76,ACCENT);text('6 / 6',M+15,y+12,30,'InterB',FOREST);text('contrôles NoSQL réels réussis (RF=1 et RF=3)',M+133,y+18,12,'InterB',GREEN);text('REAL NOSQL VERIFICATION PASSED',M+133,y+42,10,'Inter',INK)
y+=90
y=table(['Contrôle réel','Résultat fourni'],[
('API et DB','PASS : mode nosql, Cassandra et Redis, RF=1 et RF=3'),
('Schéma CQL','PASS : 12 tables, NetworkTopologyStrategy'),
('Concurrence','PASS : batch conditionnel ; un seul gagnant'),
('Redis et favoris','PASS : TTL réels (annonce, disponibilité, session, panier) ; favoris Cassandra'),
('Réservation','PASS : commande/lignes, suppression panier, idempotence, conflit'),
('Annulation','PASS : libération des nuits Cassandra')],[145,370],y,8.8)
y=heading('34 tests locaux réussis',M,y)
y=para('Tests HTTP/métier en démo, contrôleur HA simulé, migration et persistance des configurations, chargement CQL et LWT. Smoke HTTP démo et contrat JavaScript/API réussis ; navigateur complet indisponible.',M,y,CW,10)+12
y=heading('Validation à terminer',M,y)
y=bullet('HA RF=3 : panne Cassandra et d’un Sentinel réussies. Promotion Redis : timeout avant correction. Migrer avec ops/upgrade_ha.py puis relancer ops/ha_drill.py ; conserver son rapport réel.',M,y)
y=bullet('Les maquettes suffisent au cahier des charges ; le test Chromium facultatif reste non exécuté.',M,y)
y=note('Les résultats réels proviennent de la console utilisateur. Le correctif IP fixes supprime la dépendance DNS du protocole Sentinel ; Docker n’est pas disponible dans cet environnement. Les tests locaux ne prouvent pas un basculement réel.',y)
finish(12)
# 13
y=header(13,'Exécution','Démarrage et remise','Le code, les scripts, le rapport et la capsule vidéo accompagnent le projet.')
y=heading('Profil réel (recommandé)',M,y)
y=code('$env:SEJOURA_PORT = "8085"\ndocker compose up -d --build\ndocker compose ps\ndocker compose exec -T app python ops/verify_nosql.py --expect-rf 1',y)
y=para('Ouvrir http://localhost:8085, puis /api/health. Attendre la santé des services. Pour HA existant : suivre DEMARRAGE_CORRIGE.md, lancer py -3 ops/upgrade_ha.py puis py -3 ops/ha_drill.py. Ne jamais supprimer les volumes.',M,y,CW,10)+14
y=heading('Plan B local sans dépendances',M,y)
y=code('python -m app.server --mode demo\n# ou start_demo.bat sous Windows',y)
y=para('Le mode démo permet de montrer le parcours hors ligne ; il utilise SQLite et un cache Python en mémoire. Ne pas le confondre avec Cassandra et Redis réels.',M,y,CW,10)+14
y=heading('Conclusion et axes d’industrialisation',M,y)
y=para('Séjoura conçoit la séparation des responsabilités entre données persistantes et temporaires, et applique des lectures orientées requêtes ainsi que des contrôles de concurrence. Une exploitation réelle exige notamment déploiement sur plusieurs hôtes, TLS et secrets, limitation de débit, idempotence multi-instance, reprise distribuée, file fiable, pagination et tests sous charge. L’application est un prototype académique.',M,y,CW,10)+15
y=heading('Remise',M,y)
y=bullet('Document écrit : présent dossier (architecture, schéma, Redis et maquettes).',M,y)
y=bullet('Capsule : présentation visuelle française et narration anglaise synthétique, fournie en MP4. Lien à créer sur une plateforme approuvée et à tester avant envoi.',M,y)
y=bullet('Archive : code, schéma, compose, tests, README et guide de soutenance.',M,y)
y=note('Source des exigences : cahier des charges « mini projet DSIA-5 étudiant étranger(2).pdf ». Échéance indiquée : jeudi 24 décembre 2026. Aucune publication ou soumission automatique n’a été effectuée.',y)
finish(13)
c.save()
print(out/'Sejoura_Rapport_Final.pdf')
