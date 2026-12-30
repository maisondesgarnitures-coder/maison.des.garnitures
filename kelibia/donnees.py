# -*- coding: utf-8 -*-
"""
Donnees de demarrage de Ikrilidar : quartiers, experiences du Passeport et
maisons de demonstration.

Tout ceci se modifie ensuite dans l'administration. Les maisons sont fictives
mais plausibles : elles servent a montrer le site avant que les vraies
maisons soient saisies. Les positions sur la cote dessinee (cote_x, cote_y)
sont dans le repere du dessin (0-1000 x 0-700), pas des coordonnees GPS ;
les coordonnees GPS approximatives servent au lien « Ouvrir dans Maps ».
"""

QUARTIERS = [
    # cle, nom fr, nom ar, nom en, description fr, position sur le dessin
    dict(cle="petit-paris", nom="Petit Paris", nom_ar="بيتي باري", nom_en="Petit Paris",
         description="Tout au nord de la baie, là où la plage s'élargit et où les maisons sont espacées. Le quartier des familles qui reviennent chaque été.",
         cote_x=560, cote_y=95, lat=36.878, lng=11.098),
    dict(cle="mansoura", nom="Mansoura", nom_ar="المنصورة", nom_en="Mansoura",
         description="La plage la plus connue de Kélibia : sable blanc, eau peu profonde, vent qui fait le bonheur des kitesurfeurs l'après-midi.",
         cote_x=590, cote_y=215, lat=36.862, lng=11.106),
    dict(cle="port", nom="Le Port et le Fort", nom_ar="الميناء والقلعة", nom_en="Harbour and Fort",
         description="Au pied du Borj, le port de pêche, les restaurants de poisson, la criée du matin. Vivant, parfois bruyant, toujours vrai.",
         cote_x=640, cote_y=350, lat=36.842, lng=11.118),
    dict(cle="fatha-chkilia", nom="Fatha Chkilia", nom_ar="فتحة الشكيلية", nom_en="Fatha Chkilia",
         description="Juste après le port, au début de la route de Mansoura : la plage que les Kélibiens appellent Fatha Chkilia, sable clair et eau transparente, avec des maisons à quelques pas de la mer.",
         cote_x=668, cote_y=318, lat=36.8437, lng=11.1218),
    dict(cle="medina", nom="Vieille ville", nom_ar="المدينة العتيقة", nom_en="Old town",
         description="Patios, voûtes et portes bleues, à dix minutes à pied du port. Les maisons d'autrefois, rénovées avec soin ou pas du tout.",
         cote_x=430, cote_y=360, lat=36.847, lng=11.094),
    dict(cle="hammam-jebli", nom="Hammam Jebli", nom_ar="حمام الجبلي", nom_en="Hammam Jebli",
         description="Au sud du Fort, une côte plus sauvage, des criques et des maisons posées dans les figuiers de Barbarie.",
         cote_x=560, cote_y=500, lat=36.822, lng=11.105),
    dict(cle="dar-allouche", nom="Dar Allouche et Kerkouane", nom_ar="دار علوش وكركوان", nom_en="Dar Allouche and Kerkouane",
         description="Vingt minutes au nord, le village des pêcheurs et le site punique de Kerkouane. Pour ceux qui veulent le silence.",
         cote_x=470, cote_y=30, lat=36.91, lng=11.08),
]

# Les destinations : toutes ouvertes, un proprietaire peut publier partout en Tunisie (« Ailleurs en Tunisie » couvre le reste).
# Chaque destination a sa page, ses quartiers, sa carte et son passeport. Tout se modifie dans l'administration.
DESTINATIONS = [
    dict(cle="kelibia", nom="Kélibia", nom_ar="قليبية", nom_en="Kelibia",
         region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="Le sable blanc, la mer claire, les soirées", accroche_ar="الرمل الأبيض، البحر الصافي، السهرات", accroche_en="White sand, clear sea, long evenings",
         texte="Kélibia, c'est une plage de sable blanc qui finit au pied d'un fort, une eau qu'on voit au travers, et des soirées qui commencent quand le Fort s'allume.",
         texte_ar="قليبية شاطئ من الرمل الأبيض ينتهي عند أقدام قلعة، وماء يُرى قاعه، وسهرات تبدأ حين تُضاء القلعة.",
         texte_en="Kelibia is a white-sand beach ending at the foot of a fort, water you can see through, and evenings that begin when the Fort lights up.",
         lat=36.848, lng=11.094, zoom=13, rayon_km=18,
         photo="kelibia/hero-jour.jpg", photo_soir="kelibia/hero-soir.jpg", photo_nuit="kelibia/hero-nuit.jpg",
         legende="La plage de Mansoura et le Fort, Kélibia", legende_ar="شاطئ المنصورة والقلعة، قليبية", legende_en="Mansoura beach and the Fort, Kelibia",
         repere_nom="Le Fort", repere_lat=36.8452, repere_lng=11.1175,
         active=True, bientot=False, ordre=0,
         vitrine=[
             dict(titre="La plage de Mansoura", titre_ar="شاطئ المنصورة", titre_en="Mansoura beach",
                  texte="Du sable blanc et fin, une eau turquoise peu profonde. Le matin, elle est à vous.",
                  texte_ar="رمل أبيض ناعم وماء فيروزي ضحل. في الصباح، الشاطئ لك وحدك.",
                  texte_en="Fine white sand and shallow turquoise water. In the morning it is all yours.",
                  lien="Voir les maisons les pieds dans l'eau", lien_ar="بيوت على الماء", lien_en="Houses by the water",
                  photo="kelibia/plage.jpg", cible="ambiance:pieds_eau"),
             dict(titre="Les soirées", titre_ar="السهرات", titre_en="The evenings",
                  texte="Le Fort éclairé, la corniche, les terrasses du port, le festival du film en août.",
                  texte_ar="القلعة مضاءة، الكورنيش، مقاهي الميناء، ومهرجان السينما في أوت.",
                  texte_en="The lit Fort, the corniche, the harbour terraces, the film festival in August.",
                  lien="Le Passeport Kélibia", lien_ar="جواز قليبية", lien_en="The Kelibia Passport",
                  photo="kelibia/soiree.jpg", cible="passeport"),
             dict(titre="Le port et la criée", titre_ar="الميناء وسوق السمك", titre_en="The harbour and fish market",
                  texte="Les barques rentrent avec la nuit. Le poisson du soir se choisit sur le quai.",
                  texte_ar="تعود القوارب مع الليل. سمك العشاء يُختار على الرصيف.",
                  texte_en="The boats come in with the night. Dinner is chosen on the quay.",
                  lien="Les maisons du port", lien_ar="بيوت الميناء", lien_en="Harbour houses",
                  photo="kelibia/port.jpg", cible="quartier:port"),
         ]),
    dict(cle="el-haouaria", nom="El Haouaria", nom_ar="الهوارية", nom_en="El Haouaria", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="La pointe du Cap Bon, face à la Sicile", accroche_ar="رأس الوطن القبلي، قبالة صقلية", accroche_en="The tip of Cap Bon, facing Sicily",
         lat=37.05, lng=11.01, zoom=13, rayon_km=15, active=True, bientot=False, ordre=1,
         photo="villes/el-haouaria.jpg", legende="Les rochers et l'eau claire d'El Haouaria", legende_ar="صخور الهوارية ومياهها الصافية", legende_en="The rocks and clear water of El Haouaria"),
    dict(cle="korba", nom="Korba", nom_ar="قربة", nom_en="Korba", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="La lagune aux flamants et les longues plages", accroche_ar="بحيرة النحام والشواطئ الطويلة", accroche_en="The flamingo lagoon and long beaches",
         lat=36.578, lng=10.858, zoom=13, rayon_km=15, active=True, bientot=False, ordre=6,
         photo="villes/korba.jpg", legende="Les flamants roses de la lagune de Korba", legende_ar="طيور النحام الوردي في بحيرة قربة", legende_en="The pink flamingos of Korba lagoon"),
    dict(cle="nabeul", nom="Nabeul", nom_ar="نابل", nom_en="Nabeul", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="La poterie, les orangers, la plage de la ville", accroche_ar="الفخار والبرتقال وشاطئ المدينة", accroche_en="Pottery, orange groves and the town beach",
         lat=36.456, lng=10.735, zoom=13, rayon_km=15, active=True, bientot=False, ordre=9,
         photo="villes/nabeul.jpg", legende="Le ponton de la plage de Nabeul au couchant", legende_ar="رصيف شاطئ نابل عند الغروب", legende_en="The pier on Nabeul beach at sunset"),
    dict(cle="hammamet", nom="Hammamet", nom_ar="الحمامات", nom_en="Hammamet", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="La médina sur la mer et les jardins de Yasmine", accroche_ar="المدينة على البحر وحدائق ياسمين", accroche_en="The medina on the sea and the Yasmine gardens",
         lat=36.40, lng=10.61, zoom=13, rayon_km=18, active=True, bientot=False, ordre=10,
         photo="villes/hammamet.jpg", legende="Les remparts de la médina de Hammamet, face à la mer", legende_ar="أسوار مدينة الحمامات العتيقة على البحر", legende_en="The medina walls of Hammamet, facing the sea"),
    dict(cle="bizerte", nom="Bizerte", nom_ar="بنزرت", nom_en="Bizerte", region="Nord", region_ar="الشمال", region_en="North",
         accroche="Le vieux port, le cap et les plages du nord", accroche_ar="الميناء القديم والرأس وشواطئ الشمال", accroche_en="The old harbour, the cape and the northern beaches",
         lat=37.274, lng=9.873, zoom=12, rayon_km=25, active=True, bientot=False, ordre=17,
         photo="villes/bizerte.jpg", legende="Le vieux port de Bizerte", legende_ar="الميناء القديم ببنزرت", legende_en="The old harbour of Bizerte"),
    dict(cle="tabarka", nom="Tabarka", nom_ar="طبرقة", nom_en="Tabarka", region="Nord-Ouest", region_ar="الشمال الغربي", region_en="North-West",
         accroche="Le corail, les aiguilles et la forêt jusqu'à la mer", accroche_ar="المرجان والإبر والغابة حتى البحر", accroche_en="Coral, the Needles and forest down to the sea",
         lat=36.954, lng=8.758, zoom=13, rayon_km=20, active=True, bientot=False, ordre=21,
         photo="villes/tabarka.jpg", legende="Le fort génois de Tabarka", legende_ar="القلعة الجنوية بطبرقة", legende_en="The Genoese fort of Tabarka"),
    dict(cle="sidi-bou-said", nom="Sidi Bou Saïd et Carthage", nom_ar="سيدي بوسعيد وقرطاج", nom_en="Sidi Bou Said and Carthage", region="Tunis", region_ar="تونس", region_en="Tunis",
         accroche="Le bleu et blanc au-dessus du golfe", accroche_ar="الأزرق والأبيض فوق الخليج", accroche_en="Blue and white above the gulf",
         lat=36.871, lng=10.341, zoom=13, rayon_km=12, active=True, bientot=False, ordre=13,
         photo="villes/sidi-bou-said.jpg", legende="Les toits blancs et bleus de Sidi Bou Saïd", legende_ar="سطوح سيدي بوسعيد البيضاء والزرقاء", legende_en="The white and blue rooftops of Sidi Bou Said"),
    dict(cle="sousse", nom="Sousse", nom_ar="سوسة", nom_en="Sousse", region="Sahel", region_ar="الساحل", region_en="Sahel",
         accroche="La médina classée, le ribat et la grande plage", accroche_ar="المدينة المصنفة والرباط والشاطئ الكبير", accroche_en="The listed medina, the ribat and the long beach",
         lat=35.825, lng=10.637, zoom=12, rayon_km=20, active=True, bientot=False, ordre=26,
         photo="villes/sousse.jpg", legende="Les remparts de la médina de Sousse", legende_ar="أسوار مدينة سوسة العتيقة", legende_en="The medina walls of Sousse"),
    dict(cle="monastir", nom="Monastir", nom_ar="المنستير", nom_en="Monastir", region="Sahel", region_ar="الساحل", region_en="Sahel",
         accroche="Le ribat sur l'eau et la marina", accroche_ar="الرباط على الماء والمرسى", accroche_en="The ribat on the water and the marina",
         lat=35.777, lng=10.826, zoom=13, rayon_km=15, active=True, bientot=False, ordre=27,
         photo="villes/monastir.jpg", legende="Le Ribat de Monastir", legende_ar="رباط المنستير", legende_en="The Ribat of Monastir"),
    dict(cle="mahdia", nom="Mahdia", nom_ar="المهدية", nom_en="Mahdia", region="Sahel", region_ar="الساحل", region_en="Sahel",
         accroche="La presqu'île, le cimetière marin et le sable le plus fin", accroche_ar="شبه الجزيرة والمقبرة البحرية وأنعم الرمال", accroche_en="The peninsula, the seaside cemetery and the finest sand",
         lat=35.504, lng=11.062, zoom=13, rayon_km=15, active=True, bientot=False, ordre=28,
         photo="villes/mahdia.jpg", legende="Le vieux port de Mahdia au soir", legende_ar="ميناء المهدية القديم في المساء", legende_en="The old harbour of Mahdia in the evening"),
    dict(cle="djerba", nom="Djerba", nom_ar="جربة", nom_en="Djerba", region="Sud", region_ar="الجنوب", region_en="South",
         accroche="L'île des menzels, des palmiers et des plages de Sidi Mahrez", accroche_ar="جزيرة المنازل والنخيل وشواطئ سيدي محرز", accroche_en="The island of menzels, palm trees and Sidi Mahrez beaches",
         lat=33.807, lng=10.845, zoom=11, rayon_km=30, active=True, bientot=False, ordre=34,
         photo="villes/djerba.jpg", legende="Les dromadaires sur la plage, Djerba", legende_ar="الجمال على شاطئ جربة", legende_en="Camels on the beach, Djerba"),
    dict(cle="la-marsa", nom="La Marsa et Gammarth", nom_ar="المرسى وقمرت", nom_en="La Marsa and Gammarth", region="Tunis", region_ar="تونس", region_en="Tunis",
         accroche="Les plages de la banlieue nord et les cafés de la corniche", accroche_ar="شواطئ الضاحية الشمالية ومقاهي الكورنيش", accroche_en="The northern suburb beaches and the corniche cafés",
         lat=36.885, lng=10.32, zoom=13, rayon_km=12, active=True, bientot=False, ordre=14,
         photo="villes/la-marsa.jpg", legende="La plage de La Marsa vue d'en haut", legende_ar="شاطئ المرسى من الأعلى", legende_en="La Marsa beach seen from above"),
    dict(cle="kerkennah", nom="Kerkennah", nom_ar="قرقنة", nom_en="Kerkennah", region="Sfax", region_ar="صفاقس", region_en="Sfax",
         accroche="L'archipel plat, les felouques et le silence", accroche_ar="الأرخبيل المنبسط والفلايك والهدوء", accroche_en="The flat archipelago, feluccas and silence",
         lat=34.70, lng=11.20, zoom=11, rayon_km=25, active=True, bientot=False, ordre=33,
         photo="villes/kerkennah.jpg", legende="Le port de pêche de Mellita, Kerkennah", legende_ar="ميناء الصيد بمليتة، قرقنة", legende_en="Mellita fishing harbour, Kerkennah"),
    dict(cle="zarzis", nom="Zarzis", nom_ar="جرجيس", nom_en="Zarzis", region="Sud", region_ar="الجنوب", region_en="South",
         accroche="Les palmiers jusqu'à la plage, sur la route de Djerba", accroche_ar="النخيل حتى الشاطئ، على طريق جربة", accroche_en="Palm trees down to the beach, on the road to Djerba",
         lat=33.504, lng=11.112, zoom=12, rayon_km=25, active=True, bientot=False, ordre=35,
         photo="villes/zarzis.jpg", legende="L'eau transparente du port d'Aghir, Zarzis", legende_ar="المياه الشفافة بميناء أغير، جرجيس", legende_en="The clear water of Aghir harbour, Zarzis"),
    dict(cle="tozeur", nom="Tozeur et Nefta", nom_ar="توزر ونفطة", nom_en="Tozeur and Nefta", region="Sud-Ouest", region_ar="الجنوب الغربي", region_en="South-West",
         accroche="La palmeraie, les oasis de montagne et le désert", accroche_ar="الواحة وواحات الجبل والصحراء", accroche_en="The palm grove, mountain oases and the desert",
         lat=33.92, lng=8.13, zoom=12, rayon_km=35, active=True, bientot=False, ordre=40,
         photo="villes/tozeur.jpg", legende="L'oasis de montagne de Chebika, près de Tozeur", legende_ar="واحة الشبيكة الجبلية قرب توزر", legende_en="The mountain oasis of Chebika, near Tozeur"),
    dict(cle="douz", nom="Douz", nom_ar="دوز", nom_en="Douz", region="Sud", region_ar="الجنوب", region_en="South",
         accroche="La porte du Sahara et les dunes", accroche_ar="باب الصحراء والكثبان", accroche_en="The gateway to the Sahara and the dunes",
         lat=33.46, lng=9.02, zoom=12, rayon_km=30, active=True, bientot=False, ordre=39,
         photo="villes/douz.jpg", legende="Les dunes du Grand Erg oriental, Douz", legende_ar="كثبان العرق الشرقي الكبير، دوز", legende_en="The dunes of the Grand Erg Oriental, Douz"),
    dict(cle="ain-draham", nom="Aïn Draham", nom_ar="عين دراهم", nom_en="Ain Draham", region="Nord-Ouest", region_ar="الشمال الغربي", region_en="North-West",
         accroche="La montagne, la forêt de chênes-lièges et la fraîcheur", accroche_ar="الجبل وغابة الفلين والنسمة الباردة", accroche_en="Mountains, cork-oak forest and cool air",
         lat=36.78, lng=8.69, zoom=13, rayon_km=20, active=True, bientot=False, ordre=22,
         photo="villes/ain-draham.jpg", legende="Aïn Draham et ses toits rouges dans la forêt", legende_ar="عين دراهم وسطوحها الحمراء وسط الغابة", legende_en="Ain Draham and its red roofs in the forest"),
    dict(cle="hammam-ghezaz", nom="Hammam Ghezaz", nom_ar="حمام الغزاز", nom_en="Hammam Ghezaz", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="La longue plage de sable et les sources chaudes, à deux pas de Kerkouane", accroche_ar="الشاطئ الرملي الطويل والعيون الساخنة، على خطوات من كركوان", accroche_en="The long sandy beach and hot springs, a stone's throw from Kerkouane",
         lat=36.937, lng=11.044, zoom=13, rayon_km=9, active=True, bientot=False, ordre=2,
         photo="villes/hammam-ghezaz.jpg", legende="La plage de sable blanc de Hammam Ghezaz", legende_ar="شاطئ الرمل الأبيض بحمام الأغزاز", legende_en="The white sand beach of Hammam Ghezaz"),
    dict(cle="kerkouane", nom="Kerkouane", nom_ar="كركوان", nom_en="Kerkouane", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="La cité punique au bord de l'eau et les criques du bout du Cap", accroche_ar="المدينة البونية على حافة الماء وخلجان طرف الرأس", accroche_en="The seaside Punic city and the coves at the tip of the Cape",
         lat=36.946, lng=11.099, zoom=13, rayon_km=7, active=True, bientot=False, ordre=3,
         photo="villes/kerkouane.jpg", legende="Les ruines puniques de Kerkouane face à la mer", legende_ar="أطلال كركوان البونية المطلة على البحر", legende_en="The Punic ruins of Kerkouane facing the sea"),
    dict(cle="dar-allouch", nom="Dar Allouch", nom_ar="دار علوش", nom_en="Dar Allouch", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="Les plages sauvages entre falaises et dunes, face à la Sicile", accroche_ar="الشواطئ البرية بين الجروف والكثبان، قبالة صقلية", accroche_en="Wild beaches between cliffs and dunes, facing Sicily",
         lat=36.966, lng=11.013, zoom=13, rayon_km=7, active=True, bientot=False, ordre=4,
         photo="villes/dar-allouch.jpg", legende="Une aigrette au-dessus des dunes de Dar Allouch", legende_ar="طائر البلشون فوق كثبان دار علوش", legende_en="An egret over the dunes of Dar Allouch"),
    dict(cle="menzel-temime", nom="Menzel Temime", nom_ar="منزل تميم", nom_en="Menzel Temime", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="Les plages de Lebna et de Sidi Mansour, le marché et les champs de piments", accroche_ar="شواطئ لبنة وسيدي منصور والسوق وحقول الفلفل", accroche_en="Lebna and Sidi Mansour beaches, the market and the pepper fields",
         lat=36.781, lng=10.99, zoom=12, rayon_km=12, active=True, bientot=False, ordre=5,
         photo="villes/menzel-temime.jpg", legende="La plage de Menzel Temime au soir", legende_ar="شاطئ منزل تميم في المساء", legende_en="Menzel Temime beach in the evening"),
    dict(cle="tazarka", nom="Tazarka", nom_ar="تازركة", nom_en="Tazarka", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="Le village de bord de mer, sa plage et son festival d'été", accroche_ar="قرية الساحل وشاطئها ومهرجانها الصيفي", accroche_en="The seaside village, its beach and summer festival",
         lat=36.556, lng=10.835, zoom=13, rayon_km=7, active=True, bientot=False, ordre=7),
    dict(cle="maamoura", nom="Maamoura", nom_ar="المعمورة", nom_en="Maamoura", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="Une plage familiale de sable fin entre Nabeul et Korba", accroche_ar="شاطئ عائلي من الرمل الناعم بين نابل وقربة", accroche_en="A family beach of fine sand between Nabeul and Korba",
         lat=36.467, lng=10.8, zoom=13, rayon_km=6, active=True, bientot=False, ordre=8,
         photo="villes/maamoura.jpg", legende="Lever du soleil sur la côte de Béni Khiar, voisine de Maamoura", legende_ar="شروق الشمس على ساحل بني خيار المجاور للمعمورة", legende_en="Sunrise on the Béni Khiar coast, next to Maamoura"),
    dict(cle="soliman", nom="Soliman", nom_ar="سليمان", nom_en="Soliman", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="La plage de Soliman et les bords du golfe de Tunis", accroche_ar="شاطئ سليمان وضفاف خليج تونس", accroche_en="Soliman beach and the shores of the Gulf of Tunis",
         lat=36.7, lng=10.49, zoom=12, rayon_km=10, active=True, bientot=False, ordre=11,
         photo="villes/soliman.jpg", legende="La plage de Soliman et les montagnes", legende_ar="شاطئ سليمان والجبال", legende_en="Soliman beach and the mountains"),
    dict(cle="korbous", nom="Korbous", nom_ar="قربص", nom_en="Korbous", region="Cap Bon", region_ar="الوطن القبلي", region_en="Cap Bon",
         accroche="Les sources chaudes qui tombent dans la mer et la route en corniche", accroche_ar="العيون الساخنة التي تنساب إلى البحر وطريق الكورنيش", accroche_en="Hot springs tumbling into the sea and the corniche road",
         lat=36.823, lng=10.571, zoom=13, rayon_km=8, active=True, bientot=False, ordre=12,
         photo="villes/korbous.jpg", legende="Korbous, accroché à la falaise au-dessus du golfe", legende_ar="قربص المتشبثة بالجرف فوق الخليج", legende_en="Korbous, clinging to the cliff above the gulf"),
    dict(cle="raf-raf", nom="Raf Raf et Ghar El Melh", nom_ar="رفراف وغار الملح", nom_en="Raf Raf and Ghar El Melh", region="Nord", region_ar="الشمال", region_en="North",
         accroche="La plage face à l'île Pilau et le port endormi de Ghar El Melh", accroche_ar="الشاطئ قبالة جزيرة بيلاو وميناء غار الملح الهادئ", accroche_en="The beach facing Pilau island and the sleepy port of Ghar El Melh",
         lat=37.182, lng=10.187, zoom=12, rayon_km=10, active=True, bientot=False, ordre=18,
         photo="villes/raf-raf.jpg", legende="La baie de Raf Raf vue des collines", legende_ar="خليج رفراف من التلال", legende_en="Raf Raf bay seen from the hills"),
    dict(cle="cap-serrat", nom="Cap Serrat et Sidi Mechrig", nom_ar="رأس سرّاط وسيدي مشرق", nom_en="Cap Serrat and Sidi Mechrig", region="Nord", region_ar="الشمال", region_en="North",
         accroche="Les plages désertes de la côte sauvage, entre forêt et mer", accroche_ar="شواطئ الساحل البري المقفرة، بين الغابة والبحر", accroche_en="Deserted beaches on the wild coast, between forest and sea",
         lat=37.222, lng=9.226, zoom=11, rayon_km=18, active=True, bientot=False, ordre=19,
         photo="villes/cap-serrat.jpg", legende="La plage sauvage de Cap Serrat", legende_ar="شاطئ رأس سراط البري", legende_en="The wild beach of Cap Serrat"),
    dict(cle="tunis", nom="Tunis et la médina", nom_ar="تونس والمدينة العتيقة", nom_en="Tunis and the medina", region="Tunis", region_ar="تونس", region_en="Tunis",
         accroche="La médina classée, l'avenue Bourguiba et les cafés du Belvédère", accroche_ar="المدينة العتيقة المصنفة وشارع بورقيبة ومقاهي البلفدير", accroche_en="The listed medina, Avenue Bourguiba and the Belvedere cafés",
         lat=36.8, lng=10.17, zoom=12, rayon_km=9, active=True, bientot=False, ordre=15,
         photo="villes/tunis.jpg", legende="La cour de la mosquée Zitouna, dans la médina", legende_ar="صحن جامع الزيتونة في المدينة العتيقة", legende_en="The courtyard of the Zitouna mosque, in the medina"),
    dict(cle="hammam-lif", nom="Hammam Lif et Borj Cédria", nom_ar="حمام الأنف وبرج السدرية", nom_en="Hammam Lif and Borj Cedria", region="Tunis", region_ar="تونس", region_en="Tunis",
         accroche="Les plages de la banlieue sud au pied du Boukornine", accroche_ar="شواطئ الضاحية الجنوبية عند سفح بوقرنين", accroche_en="The southern suburb beaches at the foot of Mount Boukornine",
         lat=36.722, lng=10.355, zoom=12, rayon_km=9, active=True, bientot=False, ordre=16,
         photo="villes/hammam-lif.jpg", legende="La plage de Hammam Lif et le Boukornine", legende_ar="شاطئ حمام الأنف وجبل بوقرنين", legende_en="Hammam Lif beach and Mount Boukornine"),
    dict(cle="zaghouan", nom="Zaghouan", nom_ar="زغوان", nom_en="Zaghouan", region="Nord", region_ar="الشمال", region_en="North",
         accroche="Le Temple des Eaux et la montagne, à une heure de Tunis", accroche_ar="معبد المياه والجبل، على ساعة من تونس", accroche_en="The Water Temple and the mountain, an hour from Tunis",
         lat=36.402, lng=10.143, zoom=12, rayon_km=12, active=True, bientot=False, ordre=20,
         photo="villes/zaghouan.jpg", legende="Le djebel Zaghouan au-dessus de la ville", legende_ar="جبل زغوان فوق المدينة", legende_en="Mount Zaghouan above the town"),
    dict(cle="hergla", nom="Hergla", nom_ar="هرقلة", nom_en="Hergla", region="Sahel", region_ar="الساحل", region_en="Sahel",
         accroche="Le village blanc sur sa falaise et la plage qui n'en finit pas", accroche_ar="القرية البيضاء على جرفها والشاطئ الذي لا ينتهي", accroche_en="The white village on its cliff and the endless beach",
         lat=36.03, lng=10.51, zoom=13, rayon_km=8, active=True, bientot=False, ordre=24,
         photo="villes/hergla.jpg", legende="Le village blanc d'Hergla sur sa falaise", legende_ar="قرية هرقلة البيضاء على جرفها", legende_en="The white village of Hergla on its cliff"),
    dict(cle="port-el-kantaoui", nom="Port El Kantaoui", nom_ar="القنطاوي", nom_en="Port El Kantaoui", region="Sahel", region_ar="الساحل", region_en="Sahel",
         accroche="La marina, le golf et les plages au nord de Sousse", accroche_ar="المرسى وملعب الغولف والشواطئ شمال سوسة", accroche_en="The marina, the golf course and the beaches north of Sousse",
         lat=35.893, lng=10.597, zoom=13, rayon_km=6, active=True, bientot=False, ordre=25,
         photo="villes/port-el-kantaoui.jpg", legende="La marina de Port El Kantaoui", legende_ar="مرسى القنطاوي", legende_en="The marina of Port El Kantaoui"),
    dict(cle="chebba", nom="Chebba et Salakta", nom_ar="الشابة وسلقطة", nom_en="Chebba and Salakta", region="Sahel", region_ar="الساحل", region_en="Sahel",
         accroche="Le cap, les plages de sable blanc et les barques des pêcheurs", accroche_ar="الرأس وشواطئ الرمل الأبيض وقوارب الصيادين", accroche_en="The cape, white-sand beaches and the fishermen's boats",
         lat=35.3, lng=11.09, zoom=11, rayon_km=14, active=True, bientot=False, ordre=29,
         photo="villes/chebba.jpg", legende="Une felouque sur la plage de Salakta, près de Chebba", legende_ar="فلوكة على شاطئ سلقطة قرب الشابة", legende_en="A felucca on Salakta beach, near Chebba"),
    dict(cle="el-jem", nom="El Jem", nom_ar="الجم", nom_en="El Jem", region="Sahel", region_ar="الساحل", region_en="Sahel",
         accroche="Le plus bel amphithéâtre romain d'Afrique et ses nuits de festival", accroche_ar="أجمل مدرج روماني في إفريقيا ولياليه المهرجانية", accroche_en="Africa's finest Roman amphitheatre and its festival nights",
         lat=35.297, lng=10.707, zoom=13, rayon_km=8, active=True, bientot=False, ordre=30,
         photo="villes/el-jem.jpg", legende="L'amphithéâtre d'El Jem", legende_ar="مدرج الجم", legende_en="The amphitheatre of El Jem"),
    dict(cle="kairouan", nom="Kairouan", nom_ar="القيروان", nom_en="Kairouan", region="Centre", region_ar="الوسط", region_en="Centre",
         accroche="La Grande Mosquée, les bassins des Aghlabides et les tapis", accroche_ar="الجامع الكبير وفسقيات الأغالبة والزرابي", accroche_en="The Great Mosque, the Aghlabid basins and the carpets",
         lat=35.678, lng=10.097, zoom=13, rayon_km=10, active=True, bientot=False, ordre=31,
         photo="villes/kairouan.jpg", legende="La cour de la Grande Mosquée de Kairouan", legende_ar="صحن جامع عقبة بن نافع بالقيروان", legende_en="The courtyard of the Great Mosque of Kairouan"),
    dict(cle="sfax", nom="Sfax", nom_ar="صفاقس", nom_en="Sfax", region="Sfax", region_ar="صفاقس", region_en="Sfax",
         accroche="La médina aux remparts intacts et le port vers Kerkennah", accroche_ar="المدينة العتيقة بأسوارها السليمة والميناء نحو قرقنة", accroche_en="The medina with its intact walls and the port to Kerkennah",
         lat=34.74, lng=10.76, zoom=12, rayon_km=12, active=True, bientot=False, ordre=32,
         photo="villes/sfax.jpg", legende="Les remparts de la médina de Sfax", legende_ar="أسوار مدينة صفاقس العتيقة", legende_en="The ramparts of the medina of Sfax"),
    dict(cle="gabes", nom="Gabès", nom_ar="قابس", nom_en="Gabes", region="Sud", region_ar="الجنوب", region_en="South",
         accroche="La seule oasis maritime du pays, Chenini et les gorges du Oued", accroche_ar="واحة البحر الوحيدة في البلاد وشنيني وخوانق الوادي", accroche_en="The country's only seaside oasis, Chenini and the wadi gorges",
         lat=33.882, lng=10.098, zoom=12, rayon_km=14, active=True, bientot=False, ordre=36,
         photo="villes/gabes.jpg", legende="Les palmiers de l'oasis de Gabès", legende_ar="نخيل واحة قابس", legende_en="The palm trees of the Gabès oasis"),
    dict(cle="matmata", nom="Matmata", nom_ar="مطماطة", nom_en="Matmata", region="Sud", region_ar="الجنوب", region_en="South",
         accroche="Les maisons troglodytes creusées dans la montagne", accroche_ar="البيوت المحفورة في الجبل", accroche_en="Troglodyte houses dug into the mountain",
         lat=33.545, lng=9.967, zoom=12, rayon_km=12, active=True, bientot=False, ordre=37,
         photo="villes/matmata.jpg", legende="Une maison troglodyte de Matmata", legende_ar="منزل كهفي في مطماطة", legende_en="A troglodyte house in Matmata"),
    dict(cle="tataouine", nom="Tataouine et les ksour", nom_ar="تطاوين والقصور", nom_en="Tataouine and the ksour", region="Sud", region_ar="الجنوب", region_en="South",
         accroche="Chenini, Douiret et les greniers fortifiés du désert", accroche_ar="شنني ودويرات ومخازن الصحراء المحصنة", accroche_en="Chenini, Douiret and the fortified granaries of the desert",
         lat=32.93, lng=10.45, zoom=10, rayon_km=30, active=True, bientot=False, ordre=38,
         photo="villes/tataouine.jpg", legende="Les greniers du ksar Ouled Soltane", legende_ar="مخازن قصر أولاد سلطان", legende_en="The granaries of Ksar Ouled Soltane"),
    dict(cle="le-kef", nom="Le Kef", nom_ar="الكاف", nom_en="Le Kef", region="Nord-Ouest", region_ar="الشمال الغربي", region_en="North-West",
         accroche="La kasbah sur son rocher, la fraîcheur et les tables du haut pays", accroche_ar="القصبة على صخرتها ونسيم الأعالي وموائدها", accroche_en="The kasbah on its rock, cool air and the tables of the highlands",
         lat=36.174, lng=8.705, zoom=12, rayon_km=10, active=True, bientot=False, ordre=23,
         photo="villes/le-kef.jpg", legende="La kasbah du Kef au-dessus de la ville", legende_ar="قصبة الكاف فوق المدينة", legende_en="The kasbah of Le Kef above the town"),
    dict(cle="ailleurs", nom="Ailleurs en Tunisie", nom_ar="باقي تونس", nom_en="Elsewhere in Tunisia", region="Toute la Tunisie", region_ar="كل تونس", region_en="All Tunisia",
         accroche="Toutes les autres villes et villages", accroche_ar="كل المدن والقرى الأخرى", accroche_en="Every other town and village",
         lat=34.5, lng=9.6, zoom=7, rayon_km=600, active=True, bientot=False, ordre=99,
         photo="villes/ailleurs.jpg", legende="Les temples du forum de Sbeïtla", legende_ar="معابد منتدى سبيطلة", legende_en="The temples of the forum of Sbeitla"),
]


EXPERIENCES = [
    dict(cle="fort", titre="Monter au Fort au coucher du soleil", titre_ar="الصعود إلى القلعة عند الغروب", titre_en="Climb the Fort at sunset",
         categorie="patrimoine", duree="1 h 30", prix="8 DT",
         texte="Le Borj domine la mer depuis le VIe siècle. On y monte par la route du phare, on paie l'entrée, et on reste jusqu'à ce que les lumières du port s'allument. Par temps clair on voit Pantelleria.",
         texte_en="The Borj has watched the sea since the 6th century. Walk up the lighthouse road, pay the entrance, and stay until the harbour lights come on. On a clear day you can see Pantelleria.",
         quartier="port", lat=36.839, lng=11.118),
    dict(cle="criee", titre="La criée du port, à 6 h du matin", titre_ar="سوق السمك في الميناء على الساعة السادسة صباحاً", titre_en="The fish auction at 6 am",
         categorie="table", duree="1 h", prix="gratuit",
         texte="Les barques rentrent avec la nuit. Rougets, pageots, calamars, parfois une sériole. On achète directement, on fait griller au port ou chez soi.",
         texte_en="The boats come back with the night. Red mullet, sea bream, squid, sometimes an amberjack. Buy straight off the boat, grill it at the harbour or at home.",
         quartier="port", lat=36.845, lng=11.117),
    dict(cle="kerkouane", titre="Kerkouane, la ville punique qu'on n'a jamais reconstruite", titre_ar="كركوان، المدينة البونية التي لم يُعد بناؤها", titre_en="Kerkouane, the Punic town never rebuilt",
         categorie="patrimoine", duree="demi-journée", prix="8 DT",
         texte="Classée à l'UNESCO, abandonnée au IIIe siècle avant notre ère et jamais recouverte par une autre ville. On marche dans des rues de 2 300 ans, avec leurs baignoires. Prévoir un chapeau.",
         texte_en="UNESCO-listed, abandoned in the 3rd century BC and never built over. You walk 2,300-year-old streets, bathtubs included. Bring a hat.",
         quartier="dar-allouche", lat=36.946, lng=11.099),
    dict(cle="muscat", titre="Goûter le Muscat sec de Kélibia", titre_ar="تذوق مسكات قليبية الجاف", titre_en="Taste the dry Muscat of Kelibia",
         categorie="table", duree="1 h", prix="selon la bouteille",
         texte="Le seul muscat sec d'appellation en Tunisie, produit ici. Se boit très frais, avec le poisson du port. Les coopératives et quelques caves du centre en vendent.",
         texte_en="Tunisia's only appellation dry muscat, made right here. Drink it very cold with harbour fish. Cooperatives and a few shops in the centre sell it.",
         quartier="medina", lat=36.848, lng=11.092),
    dict(cle="mansoura-kite", titre="Mansoura l'après-midi, quand le vent se lève", titre_ar="المنصورة بعد الظهر حين تهب الريح", titre_en="Mansoura in the afternoon, when the wind picks up",
         categorie="mer", duree="2 h", prix="cours dès 120 DT",
         texte="Le matin, Mansoura est une piscine. Vers 14 h le vent thermique arrive et les voiles de kite colorent la baie. Deux écoles louent du matériel et donnent des cours.",
         texte_en="In the morning Mansoura is a swimming pool. Around 2 pm the thermal wind arrives and kites colour the bay. Two schools rent gear and teach.",
         quartier="mansoura", lat=36.862, lng=11.106),
    dict(cle="fifak", titre="Le festival du film amateur, chaque été", titre_ar="مهرجان الفيلم الهاوي كل صيف", titre_en="The amateur film festival, every summer",
         categorie="culture", duree="soirée", prix="gratuit",
         texte="Le FIFAK existe depuis 1964. Fin août, des projections en plein air, des débats jusqu'à tard, et la ville entière dans la rue.",
         texte_en="FIFAK has run since 1964. Late August brings open-air screenings, debates late into the night, and the whole town in the street.",
         quartier="medina", lat=36.847, lng=11.094),
    dict(cle="criques", titre="Les criques de Hammam Jebli", titre_ar="خلجان حمام الجبلي", titre_en="The coves of Hammam Jebli",
         categorie="mer", duree="demi-journée", prix="gratuit",
         texte="Au sud du Fort, la route longe une côte rocheuse. On se gare où l'on peut, on descend un sentier, et on a une crique pour soi, surtout en semaine.",
         texte_en="South of the Fort the road hugs a rocky coast. Park where you can, walk down a path, and have a cove to yourself, especially on weekdays.",
         quartier="hammam-jebli", lat=36.82, lng=11.105),
    dict(cle="el-haouaria", titre="El Haouaria et les grottes romaines", titre_ar="الهوارية والمغارات الرومانية", titre_en="El Haouaria and the Roman quarries",
         categorie="patrimoine", duree="journée", prix="5 DT",
         texte="Quarante minutes au nord, la pointe du Cap Bon. Les carrières romaines creusées dans le grès, la migration des rapaces au printemps, et la Sicile en face.",
         texte_en="Forty minutes north, the tip of Cap Bon. Roman quarries cut into the sandstone, raptor migration in spring, and Sicily across the water.",
         quartier="dar-allouche", lat=37.056, lng=11.015),
]

EQUIPEMENTS = {
    "wifi": ("Wi-Fi", "واي فاي", "Wi-Fi"),
    "clim": ("Climatisation", "تكييف", "Air conditioning"),
    "cuisine": ("Cuisine équipée", "مطبخ مجهز", "Full kitchen"),
    "terrasse": ("Terrasse", "شرفة", "Terrace"),
    "toit": ("Toit-terrasse", "سطح", "Rooftop"),
    "jardin": ("Jardin clos", "حديقة مسيّجة", "Walled garden"),
    "parking": ("Parking privé", "موقف خاص", "Private parking"),
    "lave_linge": ("Lave-linge", "غسالة", "Washing machine"),
    "bbq": ("Barbecue", "شواية", "Barbecue"),
    "vue_mer": ("Vue mer", "إطلالة على البحر", "Sea view"),
    "vue_fort": ("Vue sur un monument", "إطلالة على معلم", "Landmark view"),
    "piscine": ("Piscine", "مسبح", "Pool"),
    "bureau": ("Coin bureau", "ركن مكتب", "Desk"),
    "bebe": ("Lit bébé", "سرير طفل", "Cot"),
    "animaux": ("Animaux acceptés", "الحيوانات مقبولة", "Pets welcome"),
    "velo": ("Vélos", "دراجات", "Bikes"),
    "chauffe_eau": ("Chauffe-eau solaire", "سخان شمسي", "Solar water heater"),
    "chauffe_eau_gaz": ("Chauffe-eau à gaz", "سخان غاز", "Gas water heater"),
    "chauffe_eau_elec": ("Chauffe-eau électrique", "سخان كهربائي", "Electric water heater"),
    "tv": ("Télévision", "تلفاز", "TV"),
    "ventilo": ("Ventilateurs", "مراوح", "Fans"),
    "four_pain": ("Four à pain traditionnel", "فرن تقليدي", "Traditional bread oven"),
    "lave_vaisselle": ("Lave-vaisselle", "غسالة صحون", "Dishwasher"),
    "chauffage": ("Chauffage", "تدفئة", "Heating"),
    "cafe": ("Machine à café", "آلة قهوة", "Coffee machine"),
    "seche_cheveux": ("Sèche-cheveux", "مجفف شعر", "Hair dryer"),
    "fer": ("Fer à repasser", "مكواة", "Iron"),
    "micro_ondes": ("Micro-ondes", "ميكروويف", "Microwave"),
    "refrigerateur": ("Réfrigérateur", "ثلاجة", "Fridge"),
    "congelateur": ("Congélateur", "مجمّد", "Freezer"),
    "plain_pied": ("Accès de plain-pied", "دخول دون درج", "Step-free access"),
    "coffre": ("Coffre-fort", "خزنة", "Safe"),
    "douche_ext": ("Douche extérieure", "دش خارجي", "Outdoor shower"),
    "ascenseur": ("Ascenseur", "مصعد", "Lift"),
    "escalier": ("Escalier (sans ascenseur)", "درج (بدون مصعد)", "Stairs (no lift)"),
    "moustiquaires": ("Moustiquaires", "ناموسيات", "Mosquito nets"),
    "citerne": ("Réserve d'eau (citerne)", "خزان ماء احتياطي", "Water tank (backup supply)"),
    "gardien": ("Gardien ou résidence gardée", "حارس أو إقامة محروسة", "Guard or gated residence"),
    "detecteur_fumee": ("Détecteur de fumée", "كاشف دخان", "Smoke detector"),
    "extincteur": ("Extincteur", "طفاية حريق", "Fire extinguisher"),
    "premiers_secours": ("Trousse de premiers secours", "حقيبة إسعافات أولية", "First-aid kit"),
}

# Les equipements par famille, dans l'ordre d'affichage de la fiche (cles de traduction grp_*).
GROUPES_EQUIPEMENTS = [
    ("essentiels", ["wifi", "clim", "chauffage", "ventilo", "chauffe_eau", "chauffe_eau_gaz", "chauffe_eau_elec", "tv", "citerne"]),
    ("cuisine", ["cuisine", "refrigerateur", "lave_vaisselle", "cafe", "micro_ondes", "congelateur", "four_pain", "bbq"]),
    ("confort", ["lave_linge", "seche_cheveux", "fer", "bureau", "coffre", "moustiquaires"]),
    ("exterieur", ["terrasse", "toit", "jardin", "piscine", "douche_ext", "vue_mer", "vue_fort", "velo"]),
    ("famille", ["bebe", "animaux"]),
    ("acces", ["parking", "plain_pied", "ascenseur", "escalier"]),
    ("securite", ["gardien", "detecteur_fumee", "extincteur", "premiers_secours"]),
]
# Les essentiels dont l'absence est dite franchement sur la fiche (comme « Indisponible » chez Airbnb)
EQUIPEMENTS_ATTENDUS = ["wifi", "clim", "lave_linge", "parking"]

# Les ambiances (recherche « par envie »). Les cles correspondent aux
# traductions amb_* et au champ Maison.ambiances (liste separee par virgules).
AMBIANCES = ["pieds_eau", "vue_mer", "piscine", "famille", "amis", "long", "authentique", "medina", "nature"]

# Les equipements proposes comme filtres de recherche (les plus demandes sur les grands sites).
FILTRES_EQUIPEMENTS = ["wifi", "clim", "piscine", "parking", "cuisine", "lave_linge", "vue_mer", "terrasse", "jardin",
                       "chauffage", "animaux", "bebe", "plain_pied", "ascenseur"]

MAISONS = [
    dict(
        slug="dar-el-bahr", titre="Dar El Bahr", titre_ar="دار البحر", titre_en="Dar El Bahr",
        accroche="Une maison blanche posée sur le sable de Mansoura, à 40 pas de l'eau.",
        accroche_ar="بيت أبيض على رمل المنصورة، على بعد أربعين خطوة من الماء.",
        accroche_en="A white house set on Mansoura sand, forty steps from the water.",
        description=(
            "On entre par le jardin, on traverse le salon frais aux murs chaulés, et la terrasse "
            "donne directement sur la plage. Le matin, la mer est plate et personne n'est là ; "
            "vers 14 h le vent se lève et les kites arrivent. Trois chambres, dont une au rez-de-"
            "chaussée pour les grands-parents. La cuisine a tout ce qu'il faut pour griller le "
            "poisson acheté au port. La maison a été refaite en 2023 : fenêtres doubles, "
            "climatisation dans chaque chambre, chauffe-eau solaire. Le voisin de gauche est "
            "le propriétaire, discret et joignable."),
        quartier="petit-paris", cote_x=575, cote_y=120, lat=36.874, lng=11.1,
        chambres=3, couchages=7, sdb=2, surface=140, min_plage=1, min_port=18, min_centre=15,
        prix_base=260, prix_haute=420, prix_mois=4200, sejour_min=3, heure_arrivee="15:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,terrasse,jardin,parking,lave_linge,bbq,vue_mer,bebe,chauffe_eau,tv",
        ambiances="pieds_eau,famille", vedette=True, visitee_le="2026-10-04", note_equipe=9.2,
        proprietaire="Mounir", proprietaire_depuis=2021, delai_reponse="2 h",
        carnet=[
            ("Le pain", "Boulangerie Ben Ammar, 300 m en remontant la rue. Le pain tabouna sort à 7 h et à 17 h."),
            ("Le poisson", "Appelez Lotfi au port (numéro dans la cuisine), il met de côté ce qui est rentré le matin."),
            ("La plage à vous", "Avant 9 h et après 18 h. Entre les deux, l'été, il y a du monde devant la maison."),
            ("Le vent", "Si vous n'aimez pas le vent, l'après-midi se passe mieux dans le jardin que sur la terrasse."),
        ],
        journee=[
            ("06:40", "Le soleil se lève face à la terrasse. Café, mer plate, personne."),
            ("09:00", "Baignade avant la chaleur. L'eau est à hauteur de genoux sur 30 mètres."),
            ("13:00", "Déjeuner à l'ombre du jardin. Les murs blancs gardent le salon frais."),
            ("16:00", "Le vent est là. Les kites colorent la baie, on regarde depuis la terrasse."),
            ("19:30", "Coucher du soleil derrière la ville. Grillade, Muscat frais."),
            ("23:00", "Le phare du Fort balaie la baie toutes les douze secondes."),
        ],
        autour=[("Plage de Mansoura", "1 min", "pied"), ("Épicerie", "4 min", "pied"), ("Port et restaurants", "18 min", "pied"), ("Fort", "7 min", "voiture"), ("Kerkouane", "20 min", "voiture")],
        palette="aube",
    ),
    dict(
        slug="maison-du-phare", titre="La Maison du Phare", titre_ar="بيت المنارة", titre_en="The Lighthouse House",
        accroche="Depuis le toit, le Fort est si proche qu'on en compte les pierres.",
        accroche_ar="من السطح، القلعة قريبة إلى حد أنك تعدّ حجارتها.",
        accroche_en="From the roof, the Fort is so close you can count its stones.",
        description=(
            "Une maison de pêcheur agrandie en hauteur, dans la ruelle qui monte vers le phare. "
            "Les deux chambres sont au premier, et l'escalier continue vers un toit-terrasse qui "
            "est la vraie pièce à vivre : le Fort à gauche, le port en bas, la baie entière devant. "
            "Le soir, quand le Borj s'éclaire, on comprend pourquoi les gens reviennent. "
            "La maison est simple, propre, bien pensée. Les restaurants du port sont à trois "
            "minutes, ce qui veut dire aussi qu'on entend la vie jusqu'à minuit en août."),
        quartier="port", cote_x=655, cote_y=330, lat=36.841, lng=11.117,
        chambres=2, couchages=4, sdb=1, surface=85, min_plage=8, min_port=3, min_centre=12,
        prix_base=180, prix_haute=290, prix_mois=3000, sejour_min=2, heure_arrivee="14:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,toit,vue_mer,vue_fort,tv,lave_linge",
        ambiances="vue_mer,amis", vedette=True, visitee_le="2026-09-18", note_equipe=8.8,
        proprietaire="Samia", proprietaire_depuis=2019, delai_reponse="1 h",
        carnet=[
            ("Le toit", "Les chaises longues sont dans le coffre bleu. Le soir, prenez un pull : il y a toujours de l'air là-haut."),
            ("Le port", "Chez Ammar, demandez la daurade grillée, pas la carte. Et allez voir la criée à 6 h une fois dans votre vie."),
            ("Le bruit", "En août, les cafés du port ferment vers minuit. Les fenêtres doubles aident, les boules Quies sont dans le tiroir."),
        ],
        journee=[
            ("06:30", "Les barques rentrent. Depuis le toit, on les voit passer la digue."),
            ("08:00", "Café au port, en bas. Le pain vient de sortir."),
            ("11:00", "Baignade à la petite plage du port ou à Mansoura, 8 minutes."),
            ("18:00", "Montée au Fort, entrée 8 DT, jusqu'à la fermeture."),
            ("20:30", "Dîner au port. Le Borj s'allume au-dessus de la table."),
            ("23:30", "Retour sur le toit. Le phare, les étoiles, le vent qui tombe."),
        ],
        autour=[("Port de pêche", "3 min", "pied"), ("Fort de Kélibia", "9 min", "pied"), ("Plage du port", "5 min", "pied"), ("Mansoura", "8 min", "pied"), ("Centre-ville", "12 min", "pied")],
        palette="dore",
    ),
    dict(
        slug="dar-el-qods", titre="Dar El Qods", titre_ar="دار القدس", titre_en="Dar El Qods",
        accroche="Un patio du XIXe, des voûtes, des carreaux de ciment et un figuier au milieu.",
        accroche_ar="فناء من القرن التاسع عشر، أقواس، بلاط إسمنتي وشجرة تين في الوسط.",
        accroche_en="A 19th-century patio, vaults, cement tiles and a fig tree in the middle.",
        description=(
            "La maison appartient à la même famille depuis quatre générations. Elle a été "
            "restaurée en gardant tout ce qui pouvait l'être : les portes, les carreaux, les niches, "
            "les plafonds voûtés qui tiennent la fraîcheur sans climatisation jusqu'en juillet. "
            "Quatre chambres autour du patio, une cuisine d'été sous l'arcade, et un toit d'où l'on "
            "voit la mer entre les minarets. Ce n'est pas une maison de plage : c'est une maison de "
            "ville où l'on dort bien et d'où l'on part à pied partout."),
        quartier="medina", cote_x=420, cote_y=375, lat=36.848, lng=11.093,
        chambres=4, couchages=9, sdb=3, surface=210, min_plage=15, min_port=10, min_centre=2,
        prix_base=320, prix_haute=480, prix_mois=5500, sejour_min=3, heure_arrivee="15:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,toit,four_pain,lave_linge,tv,ventilo,bebe",
        ambiances="authentique,famille,amis", vedette=True, visitee_le="2026-11-02", note_equipe=9.5,
        proprietaire="Famille Chaabane", proprietaire_depuis=2017, delai_reponse="3 h",
        carnet=[
            ("Le four", "Le four à pain dans la cour fonctionne. Mohsen, le gardien, vous montre comment l'allumer le premier soir si vous le voulez."),
            ("Le marché", "Jeudi matin, le souk hebdomadaire est à 200 m. Légumes, poisson, épices, et le meilleur fromage de chèvre du Cap Bon."),
            ("La fraîcheur", "Fermez les volets côté rue à 10 h, ouvrez tout à 19 h. La maison a 150 ans d'expérience."),
            ("Le silence", "Le muezzin de la mosquée voisine appelle à l'aube. Certains adorent, d'autres mettent des bouchons. On préfère prévenir."),
        ],
        journee=[
            ("06:00", "L'appel à la prière, le figuier dans la lumière rasante."),
            ("08:30", "Petit déjeuner sous l'arcade : pain tabouna, huile, miel de Kélibia."),
            ("10:30", "La mer à vélo (15 min) ou le marché, selon le jour."),
            ("14:00", "Sieste. Les voûtes gardent 24 degrés quand il en fait 34 dehors."),
            ("19:00", "Le toit. La mer entre les minarets, le Fort qui s'allume."),
            ("21:00", "Dîner dans le patio, sous le figuier éclairé."),
        ],
        autour=[("Souk hebdomadaire", "3 min", "pied"), ("Cafés du centre", "2 min", "pied"), ("Port", "10 min", "pied"), ("Mansoura", "15 min", "pied"), ("Plage du port", "12 min", "pied")],
        palette="nuit",
    ),
    dict(
        slug="villa-des-figuiers", titre="Villa des Figuiers", titre_ar="فيلا التين", titre_en="Fig Tree Villa",
        accroche="Grande maison de famille avec piscine, dans les figuiers de Barbarie au-dessus des criques.",
        accroche_ar="بيت عائلي كبير مع مسبح، بين أشجار التين الشوكي فوق الخلجان.",
        accroche_en="Big family house with a pool, among prickly pears above the coves.",
        description=(
            "Sur la route de Hammam Jebli, un portail vert, un chemin de terre, et la maison "
            "au bout : plain-pied, cinq chambres, une piscine de 10 mètres orientée vers la mer "
            "qu'on aperçoit entre les cactus. La crique est à 6 minutes à pied par un sentier ; "
            "on y est souvent seul. Pour une tribu qui veut être ensemble, sans voisins, avec de "
            "la place pour les voitures et les enfants. Prévoir un véhicule : le centre est à "
            "10 minutes en voiture et rien ne se fait à pied."),
        quartier="hammam-jebli", cote_x=540, cote_y=520, lat=36.818, lng=11.103,
        chambres=5, couchages=12, sdb=4, surface=280, min_plage=6, min_port=12, min_centre=10,
        prix_base=520, prix_haute=850, prix_mois=8500, sejour_min=4, heure_arrivee="16:00", heure_depart="10:00",
        equipements="wifi,clim,cuisine,terrasse,jardin,parking,lave_linge,bbq,vue_mer,piscine,bebe,tv,chauffe_eau",
        ambiances="amis,famille", vedette=True, visitee_le="2026-10-21", note_equipe=9.0,
        proprietaire="Karim et Ines", proprietaire_depuis=2022, delai_reponse="4 h",
        carnet=[
            ("La crique", "Sentier derrière le portail, 6 minutes en descente, 9 en remontée. Prenez de l'eau et des chaussures : les rochers sont vifs."),
            ("Les courses", "Le Monoprix de Kélibia est à 10 minutes. Le vendeur de pastèques au croisement est là tout l'été, c'est le meilleur."),
            ("La piscine", "Nettoyée le lundi et le jeudi matin, vers 8 h. Nabil passe sans déranger."),
        ],
        journee=[
            ("07:00", "Piscine encore à l'ombre, les cigales pas encore réveillées."),
            ("10:00", "Descente à la crique. Snorkeling le long des rochers, poulpes et sars."),
            ("13:30", "Grand déjeuner sous la pergola. Tout le monde, enfin, à la même table."),
            ("16:30", "Piscine, sieste, cartes. Le vent de Mansoura n'arrive pas jusqu'ici."),
            ("20:00", "Coucher de soleil sur les collines. Barbecue."),
            ("22:30", "Aucune lumière autour. La Voie lactée, vraiment."),
        ],
        autour=[("Crique", "6 min", "pied"), ("Centre-ville", "10 min", "voiture"), ("Port", "12 min", "voiture"), ("Mansoura", "15 min", "voiture"), ("Menzel Temime", "20 min", "voiture")],
        palette="midi",
    ),
    dict(
        slug="studio-horizon", titre="Studio Horizon", titre_ar="ستوديو الأفق", titre_en="Studio Horizon",
        accroche="Un studio clair, une fibre rapide, un bureau face à la mer. Pour rester un mois.",
        accroche_ar="ستوديو مضيء، ألياف سريعة، مكتب أمام البحر. للبقاء شهراً.",
        accroche_en="A bright studio, fast fibre, a desk facing the sea. For staying a month.",
        description=(
            "Au dernier étage d'un petit immeuble de Mansoura, un studio de 45 m² pensé pour "
            "travailler : bureau large devant la baie vitrée, fibre 100 Mb mesurée, fauteuil "
            "correct, imprimante. Un lit double, une kitchenette, un balcon. La plage est à "
            "4 minutes. Le tarif au mois est fait pour ceux qui veulent passer l'hiver au soleil "
            "sans payer le prix d'août : de novembre à mars, Kélibia est à 17 degrés et vide."),
        quartier="mansoura", cote_x=600, cote_y=235, lat=36.86, lng=11.105,
        chambres=1, couchages=2, sdb=1, surface=45, min_plage=4, min_port=14, min_centre=12,
        prix_base=110, prix_haute=190, prix_mois=1500, sejour_min=5, heure_arrivee="14:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,terrasse,vue_mer,bureau,lave_linge,tv",
        ambiances="long,pieds_eau", vedette=False, visitee_le="2026-09-30", note_equipe=8.4,
        proprietaire="Hichem", proprietaire_depuis=2023, delai_reponse="1 h",
        carnet=[
            ("Internet", "Fibre Topnet, 100 Mb testés en octobre. La box est dans le placard de l'entrée. En cas de coupure, le partage 4G d'Ooredoo passe bien ici."),
            ("L'hiver", "Il n'y a pas de chauffage central : la clim réversible suffit, et le soleil tape dans la baie vitrée dès 9 h."),
            ("Le café", "Café Le Phare, en bas, ouvre à 6 h et a une bonne prise électrique à la table du fond."),
        ],
        journee=[
            ("07:30", "Café sur le balcon, mails, la mer qui change de couleur."),
            ("09:00", "Travail. La lumière est parfaite jusqu'à midi."),
            ("12:30", "Pause baignade, 4 minutes aller, 4 retour. Ça remet les idées en place."),
            ("14:00", "Réunions. Le vent de l'après-midi fait claquer les kites dehors."),
            ("18:00", "Fin de journée, marche sur la plage jusqu'au port."),
            ("21:00", "Dîner au port ou chez soi, selon la fatigue."),
        ],
        autour=[("Plage de Mansoura", "4 min", "pied"), ("Café Le Phare", "1 min", "pied"), ("Supérette", "3 min", "pied"), ("Port", "14 min", "pied"), ("Centre", "12 min", "pied")],
        palette="matin",
    ),
    dict(
        slug="dar-zohra", titre="Dar Zohra", titre_ar="دار زهرة", titre_en="Dar Zohra",
        accroche="Petite maison de pêcheur, bleue et blanche, à deux rues du port. Le prix le plus doux de la sélection.",
        accroche_ar="بيت صياد صغير، أزرق وأبيض، على بعد شارعين من الميناء. ألطف سعر في اختيارنا.",
        accroche_en="A small fisherman's house, blue and white, two streets from the harbour. The gentlest price here.",
        description=(
            "Deux pièces en enfilade, une cour minuscule avec une table et un jasmin, une cuisine "
            "qu'on peut traverser en deux pas. C'est petit, c'est vrai, c'est propre, et Zohra, "
            "la propriétaire, habite en face et passe dire bonjour avec des gâteaux. Pour un couple "
            "qui veut Kélibia sans fioritures, et le port à deux minutes."),
        quartier="port", cote_x=625, cote_y=365, lat=36.843, lng=11.114,
        chambres=1, couchages=3, sdb=1, surface=48, min_plage=7, min_port=2, min_centre=10,
        prix_base=95, prix_haute=150, prix_mois=1300, sejour_min=2, heure_arrivee="14:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,terrasse,ventilo,tv",
        ambiances="authentique,vue_mer", vedette=False, visitee_le="2026-10-11", note_equipe=8.1,
        proprietaire="Zohra", proprietaire_depuis=2020, delai_reponse="30 min",
        carnet=[
            ("Zohra", "Elle parle arabe, français et un peu d'italien. Si vous avez besoin de quoi que ce soit, frappez à la porte verte en face."),
            ("Le jasmin", "Il fleurit de juin à septembre. Les enfants du quartier en font des colliers pour 1 DT."),
        ],
        journee=[
            ("07:00", "Le marchand de pain passe en criant dans la rue."),
            ("09:30", "Plage du port, 7 minutes, ou Mansoura en taxi (3 DT)."),
            ("13:00", "Retour. Sieste dans la pièce du fond, la plus fraîche."),
            ("18:30", "Thé dans la cour sous le jasmin. Zohra passe peut-être."),
            ("20:00", "Le port, le poisson, le Fort allumé."),
        ],
        autour=[("Port", "2 min", "pied"), ("Plage du port", "7 min", "pied"), ("Fort", "10 min", "pied"), ("Centre", "10 min", "pied")],
        palette="dore",
    ),
    dict(
        slug="les-trois-palmiers", titre="Les Trois Palmiers", titre_ar="النخلات الثلاث", titre_en="The Three Palms",
        accroche="Maison de plage avec jardin et trois palmiers, à Petit Paris. L'adresse des étés d'enfance.",
        accroche_ar="بيت شاطئ مع حديقة وثلاث نخلات في بيتي باري. عنوان أصياف الطفولة.",
        accroche_en="Beach house with a garden and three palms, in Petit Paris. The address of childhood summers.",
        description=(
            "Une maison des années 80 qui n'essaie pas d'être autre chose : grande, pratique, "
            "avec un jardin de sable où les enfants jouent pieds nus et une plage à 2 minutes "
            "par un passage entre deux murs. Quatre chambres, deux salons, une cuisine de "
            "famille nombreuse. Rénovée sobrement en 2024 (salles de bain, cuisine, clim). "
            "Les mêmes familles tunisiennes la louent depuis vingt ans ; elle se libère cette "
            "année pour la première fois en juillet."),
        quartier="petit-paris", cote_x=555, cote_y=80, lat=36.88, lng=11.097,
        chambres=4, couchages=10, sdb=2, surface=190, min_plage=2, min_port=22, min_centre=18,
        prix_base=340, prix_haute=560, prix_mois=6000, sejour_min=5, heure_arrivee="15:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,terrasse,jardin,parking,lave_linge,bbq,bebe,tv,velo",
        ambiances="famille,pieds_eau", vedette=False, visitee_le="2026-10-04", note_equipe=8.6,
        proprietaire="Leila", proprietaire_depuis=2024, delai_reponse="2 h",
        carnet=[
            ("Les vélos", "Quatre vélos dans le garage, dont deux pour enfants. La piste le long de la plage va jusqu'au port, 20 minutes, à plat."),
            ("Le passage", "Entre les deux murs blancs à gauche du portail. Deux minutes, et vous avez les pieds dans l'eau."),
            ("Le glacier", "Camion de glaces chaque soir à 18 h au bout de la rue. Le citron est le bon choix."),
        ],
        journee=[
            ("07:30", "Petit déjeuner dans le jardin, sous les palmiers."),
            ("09:00", "Plage par le passage. Parasols plantés avant les autres."),
            ("13:00", "Déjeuner à la maison, douche de jardin, sieste des petits."),
            ("17:00", "Vélo jusqu'au port, glace au retour."),
            ("20:00", "Barbecue, tablée de dix, personne qui ne regarde son téléphone."),
        ],
        autour=[("Plage", "2 min", "pied"), ("Épicerie", "5 min", "pied"), ("Mansoura centre", "8 min", "vélo"), ("Port", "20 min", "vélo"), ("Centre", "6 min", "voiture")],
        palette="matin",
    ),
    dict(
        slug="dar-kerkouane", titre="Dar Kerkouane", titre_ar="دار كركوان", titre_en="Dar Kerkouane",
        accroche="Au bout d'une piste, entre le site punique et une plage de galets. Pour le silence absolu.",
        accroche_ar="في نهاية طريق ترابي، بين الموقع البوني وشاطئ حصى. للصمت المطلق.",
        accroche_en="At the end of a track, between the Punic site and a pebble beach. For absolute silence.",
        description=(
            "Vingt minutes au nord de Kélibia, après Dar Allouche, une maison en pierre locale "
            "construite par un architecte pour lui-même. Deux chambres, un grand volume ouvert, "
            "une terrasse qui regarde Kerkouane d'un côté et la mer de l'autre. Pas de voisin "
            "à 500 mètres. Le réseau passe, la fibre non. On vient ici pour lire, nager dans une "
            "eau transparente et ne rien faire, avec une voiture pour aller chercher le pain."),
        quartier="dar-allouche", cote_x=475, cote_y=40, lat=36.94, lng=11.09,
        chambres=2, couchages=4, sdb=2, surface=110, min_plage=3, min_port=25, min_centre=22,
        prix_base=240, prix_haute=380, prix_mois=3800, sejour_min=3, heure_arrivee="15:00", heure_depart="11:00",
        equipements="clim,cuisine,terrasse,jardin,parking,lave_linge,bbq,vue_mer,chauffe_eau,animaux",
        ambiances="authentique,long,pieds_eau", vedette=False, visitee_le="2026-09-12", note_equipe=9.1,
        proprietaire="Nadia", proprietaire_depuis=2020, delai_reponse="5 h",
        carnet=[
            ("Le réseau", "Pas de Wi-Fi. La 4G Ooredoo donne 20 Mb sur la terrasse, moins à l'intérieur. C'est volontaire."),
            ("Kerkouane", "Le site ouvre à 9 h. Allez-y à l'ouverture, vous l'aurez pour vous une heure."),
            ("Le pain", "Dar Allouche, 6 minutes en voiture. La boulangerie est à côté de la mosquée."),
        ],
        journee=[
            ("06:30", "Le soleil sort de la mer, exactement en face du lit."),
            ("08:00", "Baignade. L'eau est si claire qu'on voit les galets à 5 mètres."),
            ("10:00", "Kerkouane à pied par la piste, 25 minutes."),
            ("15:00", "Lecture, sieste, rien. C'est pour ça qu'on est venu."),
            ("19:45", "Coucher de soleil sur les collines du Cap Bon."),
            ("22:00", "Les grenouilles, les étoiles, et absolument rien d'autre."),
        ],
        autour=[("Plage de galets", "3 min", "pied"), ("Kerkouane", "25 min", "pied"), ("Dar Allouche", "6 min", "voiture"), ("Kélibia", "20 min", "voiture"), ("El Haouaria", "25 min", "voiture")],
        palette="aube",
    ),
    dict(
        slug="appartement-corniche", titre="Appartement de la Corniche", titre_ar="شقة الكورنيش", titre_en="Corniche Apartment",
        accroche="Deux chambres au-dessus de la promenade de Mansoura, balcon sur la baie, tout à pied.",
        accroche_ar="غرفتان فوق كورنيش المنصورة، شرفة على الخليج، كل شيء مشياً.",
        accroche_en="Two bedrooms above the Mansoura promenade, balcony over the bay, everything on foot.",
        description=(
            "Un appartement récent, au deuxième étage, meublé simplement et bien tenu. Le balcon "
            "fait toute la largeur et donne sur la baie ; le soir, on y dîne en regardant les "
            "familles passer sur la corniche. Deux chambres climatisées, une cuisine ouverte, un "
            "ascenseur. Pas de charme particulier mais tout ce qu'il faut, au bon endroit, au bon "
            "prix. Idéal pour deux couples ou une famille avec deux enfants."),
        quartier="mansoura", cote_x=580, cote_y=200, lat=36.864, lng=11.107,
        chambres=2, couchages=5, sdb=1, surface=75, min_plage=2, min_port=15, min_centre=12,
        prix_base=170, prix_haute=280, prix_mois=2600, sejour_min=3, heure_arrivee="15:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,terrasse,vue_mer,lave_linge,tv,bebe",
        ambiances="pieds_eau,famille", vedette=False, visitee_le="2026-10-19", note_equipe=8.0,
        proprietaire="Rim", proprietaire_depuis=2022, delai_reponse="2 h",
        carnet=[
            ("Le parking", "Dans la rue derrière, gratuit, toujours de la place avant 10 h."),
            ("La corniche", "Les marchands de glibettes et de jasmin passent vers 19 h. Les enfants adorent."),
        ],
        journee=[
            ("08:00", "Petit déjeuner sur le balcon, la baie encore grise."),
            ("09:30", "La plage, en bas, à droite. Deux minutes."),
            ("13:00", "Déjeuner à la maison, la clim qui ronronne."),
            ("18:00", "Promenade sur la corniche avec tout Kélibia."),
            ("21:00", "Dîner au balcon, les lumières du port au loin."),
        ],
        autour=[("Plage", "2 min", "pied"), ("Corniche", "0 min", "pied"), ("Restaurants", "3 min", "pied"), ("Port", "15 min", "pied"), ("Centre", "12 min", "pied")],
        palette="midi",
    ),
    dict(
        slug="dar-el-borj", titre="Dar El Borj", titre_ar="دار البرج", titre_en="Dar El Borj",
        accroche="La terrasse la plus photographiée de Kélibia : le Fort en entier, la mer derrière.",
        accroche_ar="الشرفة الأكثر تصويراً في قليبية: القلعة كاملة والبحر خلفها.",
        accroche_en="The most photographed terrace in Kelibia: the whole Fort, the sea behind.",
        description=(
            "Une maison d'architecte sur les hauteurs du port, construite autour d'une seule idée : "
            "cadrer le Fort. Le salon, la cuisine et la terrasse sont alignés sur lui. Trois "
            "chambres en contrebas, fraîches et sombres pour bien dormir. Matériaux nobles, "
            "linge de qualité, cuisine sérieuse. C'est la maison la plus chère de la sélection "
            "et elle le vaut, surtout hors saison quand la lumière est basse."),
        quartier="port", cote_x=665, cote_y=300, lat=36.84, lng=11.115,
        chambres=3, couchages=6, sdb=3, surface=165, min_plage=9, min_port=5, min_centre=14,
        prix_base=450, prix_haute=720, prix_mois=7500, sejour_min=3, heure_arrivee="16:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,terrasse,toit,parking,lave_linge,bbq,vue_mer,vue_fort,bureau,tv,chauffe_eau",
        ambiances="vue_mer,amis,long", vedette=True, visitee_le="2026-11-15", note_equipe=9.6,
        proprietaire="Yassine", proprietaire_depuis=2021, delai_reponse="1 h",
        carnet=[
            ("La lumière", "Le Fort est le plus beau à 7 h et à 19 h 30. Entre les deux, il est blanc et écrasé de soleil."),
            ("Le ménage", "Fatma passe tous les trois jours, à l'heure qui vous arrange. Dites-le-lui le premier jour."),
            ("La cave", "Six bouteilles de Muscat de Kélibia dans le cellier, 25 DT chacune, à régler au départ."),
        ],
        journee=[
            ("06:50", "Le Fort rose, la mer argent. Le meilleur quart d'heure de la journée."),
            ("09:00", "Descente au port, café, pain, poisson pour le soir."),
            ("11:00", "Mansoura ou la plage du port, selon le vent."),
            ("17:00", "Travail ou lecture sur la terrasse, le Fort qui change de couleur."),
            ("19:30", "L'heure dorée. Les photos que tout le monde fait, mais depuis chez vous."),
            ("21:30", "Dîner dehors, le Borj éclairé en face."),
        ],
        autour=[("Port", "5 min", "pied"), ("Fort", "7 min", "pied"), ("Plage du port", "9 min", "pied"), ("Mansoura", "4 min", "voiture"), ("Centre", "14 min", "pied")],
        palette="dore",
    ),
    dict(
        slug="maison-des-pecheurs", titre="Maison des Pêcheurs", titre_ar="بيت الصيادين", titre_en="Fishermen's House",
        accroche="Six couchages, une grande table, un toit pour les soirées. Entre amis, au pied du Fort.",
        accroche_ar="ستة أسرّة ومائدة كبيرة وسطح للسهرات. بين الأصدقاء عند سفح القلعة.",
        accroche_en="Sleeps six, a big table, a rooftop for evenings. With friends, at the foot of the Fort.",
        description=(
            "Deux anciennes maisons de pêcheurs réunies : trois chambres de part et d'autre d'une "
            "grande pièce commune avec une table de trois mètres, et au-dessus un toit avec des "
            "banquettes en dur, des coussins et une vue sur le port. Le quartier vit tard l'été. "
            "C'est une maison pour ceux qui aiment ça : être au milieu, descendre manger au port "
            "en cinq minutes, remonter boire un verre sur le toit."),
        quartier="port", cote_x=645, cote_y=385, lat=36.844, lng=11.116,
        chambres=3, couchages=6, sdb=2, surface=120, min_plage=6, min_port=4, min_centre=11,
        prix_base=230, prix_haute=360, prix_mois=3900, sejour_min=2, heure_arrivee="14:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,toit,vue_fort,lave_linge,bbq,tv",
        ambiances="amis,vue_mer", vedette=False, visitee_le="2026-10-27", note_equipe=8.5,
        proprietaire="Walid", proprietaire_depuis=2022, delai_reponse="2 h",
        carnet=[
            ("Le toit", "Les enceintes Bluetooth, d'accord ; mais après minuit, les voisins dorment. On compte sur vous."),
            ("Le bateau", "Walid sort en mer le matin si la météo le permet. 40 DT par personne, 3 heures, baignade au large du Fort. Demandez la veille."),
        ],
        journee=[
            ("08:00", "Café sur le toit, les barques qui rentrent."),
            ("10:00", "Sortie en mer avec Walid, ou plage du port."),
            ("14:00", "Déjeuner de poisson à la grande table."),
            ("18:30", "Montée au Fort, tous ensemble, pour le coucher."),
            ("22:00", "Le toit, les coussins, le port en bas qui ne dort pas."),
        ],
        autour=[("Port", "4 min", "pied"), ("Fort", "8 min", "pied"), ("Plage du port", "6 min", "pied"), ("Centre", "11 min", "pied")],
        palette="nuit",
    ),
    dict(
        slug="dar-amira", titre="Dar Amira", titre_ar="دار أميرة", titre_en="Dar Amira",
        accroche="Maison de ville rénovée, calme, avec un petit jardin et un bon rapport qualité-prix pour une famille.",
        accroche_ar="بيت في المدينة مجدّد وهادئ، بحديقة صغيرة وسعر مناسب لعائلة.",
        accroche_en="Renovated town house, quiet, with a small garden and good value for a family.",
        description=(
            "Dans une rue calme entre le centre et Mansoura, une maison refaite avec goût en 2025 : "
            "trois chambres, deux salles de bain neuves, un salon ouvert sur un petit jardin avec "
            "un citronnier. Pas de vue mer, mais la plage à 9 minutes à pied et la ville à 7. "
            "La bonne maison de ceux qui veulent dormir au calme, manger dehors et marcher partout."),
        quartier="medina", cote_x=470, cote_y=300, lat=36.852, lng=11.098,
        chambres=3, couchages=6, sdb=2, surface=125, min_plage=9, min_port=13, min_centre=7,
        prix_base=190, prix_haute=310, prix_mois=3200, sejour_min=3, heure_arrivee="15:00", heure_depart="11:00",
        equipements="wifi,clim,cuisine,terrasse,jardin,parking,lave_linge,bbq,bebe,tv,chauffe_eau",
        ambiances="famille,long", vedette=False, visitee_le="2026-11-08", note_equipe=8.7,
        proprietaire="Amira", proprietaire_depuis=2025, delai_reponse="1 h",
        carnet=[
            ("Le citronnier", "Servez-vous. Il en a toujours trop."),
            ("Le calme", "La rue est sans issue, il n'y passe que les voisins. Les enfants peuvent jouer devant."),
        ],
        journee=[
            ("08:00", "Petit déjeuner sous le citronnier."),
            ("09:30", "Mansoura à pied, 9 minutes par la rue des écoles."),
            ("13:30", "Retour, déjeuner, sieste au frais."),
            ("18:00", "Centre-ville à pied : marché, glaces, Muscat."),
            ("21:00", "Dîner dans le jardin. On n'entend que les voisins qui dînent aussi."),
        ],
        autour=[("Mansoura", "9 min", "pied"), ("Centre", "7 min", "pied"), ("Port", "13 min", "pied"), ("Supermarché", "5 min", "pied")],
        palette="matin",
    ),
]

AVIS = [
    ("dar-el-bahr", "Sarra B.", "Tunis", "2026-08", 10, "Trois étés qu'on cherche cette maison. Le matin la plage est vraiment vide, et Mounir est un propriétaire parfait, présent sans jamais être là."),
    ("dar-el-bahr", "Thomas L.", "Lyon", "2026-09", 9, "Exactement comme décrit, jusqu'au vent de l'après-midi qu'ils annoncent honnêtement. Le poisson de Lotfi : inoubliable."),
    ("dar-el-bahr", "Mariem K.", "Sousse", "2026-07", 9, "Grands-parents, enfants, tout le monde a trouvé sa place. La chambre du bas a sauvé mes parents de l'escalier."),
    ("maison-du-phare", "Ahmed R.", "Nabeul", "2026-08", 9, "Le toit. Juste le toit. On a passé toutes nos soirées là-haut à regarder le Fort."),
    ("maison-du-phare", "Clara M.", "Milan", "2026-06", 8, "Beautiful and honest. Yes it's noisy in the evening, they tell you, the earplugs are in the drawer. We loved it."),
    ("dar-el-qods", "Fares H.", "Tunis", "2026-10", 10, "La plus belle maison dans laquelle j'ai dormi en Tunisie. Le patio le soir, le four à pain, le marché du jeudi. On revient en avril."),
    ("dar-el-qods", "Sophie D.", "Paris", "2026-09", 9, "Un lieu habité par une histoire. La fraîcheur des voûtes est réelle, on n'a pas allumé la clim de la semaine."),
    ("villa-des-figuiers", "Houssem T.", "Tunis", "2026-08", 9, "Douze personnes, zéro conflit, c'est dire la taille de la maison. La crique du bas est un secret, gardez-le."),
    ("studio-horizon", "Jonas W.", "Berlin", "2026-11", 9, "Spent five weeks working from here. Fibre was stable, the desk is real, and November in Kelibia is a well-kept secret."),
    ("dar-zohra", "Nour et Amine", "Sfax", "2026-07", 9, "Zohra nous a apporté des makroudhs le premier soir. On a payé moins qu'un hôtel et on a eu une grand-mère en plus."),
    ("les-trois-palmiers", "Famille Gharbi", "Tunis", "2026-07", 9, "Les vélos, le passage vers la plage, le camion de glaces : nos enfants ont eu l'été qu'on a eu."),
    ("dar-kerkouane", "Inès M.", "Paris", "2026-09", 10, "Le silence le plus complet que j'aie connu. Pas de Wi-Fi, c'est écrit, c'est le but, et ça marche."),
    ("appartement-corniche", "Khaled Z.", "Tunis", "2026-08", 8, "Pratique, propre, bien placé. La corniche le soir est un spectacle. Rien de plus, rien de moins."),
    ("dar-el-borj", "Léa et Marc", "Bruxelles", "2026-10", 10, "On a payé pour la vue et on a eu la vue. Et une maison impeccable en prime. Octobre est le bon mois."),
    ("maison-des-pecheurs", "Groupe de Bizerte", "Bizerte", "2026-08", 9, "La sortie en mer avec Walid, baignade face au Fort : le meilleur moment de l'été. La grande table fait le reste."),
    ("dar-amira", "Salma F.", "Tunis", "2026-11", 9, "Une maison neuve, calme, un citronnier, et tout à pied. Amira répond en dix minutes."),
]


# Le texte arabe des experiences du Passeport (le titre arabe est dans chaque fiche ci-dessus)
TEXTES_AR_EXPERIENCES = {
    "fort": "يشرف البرج على البحر منذ القرن السادس. نصعد إليه عبر طريق الفنار، ندفع ثمن الدخول، ونبقى حتى تُضاء أنوار الميناء. وفي الأيام الصافية تُرى جزيرة بنتلاريا.",
    "criee": "تعود القوارب مع آخر الليل. تريليا، مرجان، كلمار، وأحياناً سمك السريولا. نشتري مباشرة من الصيادين، ونشوي السمك في الميناء أو في البيت.",
    "kerkouane": "مصنّفة ضمن التراث العالمي لليونسكو، هُجرت في القرن الثالث قبل الميلاد ولم تُبنَ فوقها أي مدينة أخرى. نمشي في أزقّة عمرها 2300 سنة، وما زالت أحواض الاستحمام في بيوتها. لا تنسَ القبعة.",
    "muscat": "المسكات الجاف الوحيد في تونس الحامل لتسمية المنشأ، ويُنتج هنا. يُشرب بارداً جداً مع سمك الميناء. يُباع في التعاضديات وفي بعض المحلات وسط المدينة.",
    "mansoura-kite": "في الصباح يكون بحر المنصورة هادئاً كالمسبح. وحوالي الثانية بعد الظهر تهبّ الريح فتلوّن أشرعة الكايت الخليج. مدرستان تكريان المعدّات وتقدّمان دروساً.",
    "fifak": "المهرجان الدولي لفيلم الهواة بقليبية قائم منذ سنة 1964. في أواخر أوت، عروض في الهواء الطلق، ونقاشات إلى ساعة متأخرة، والمدينة كلّها في الشارع.",
    "criques": "جنوب القلعة، يحاذي الطريق ساحلاً صخرياً. نركن السيارة حيث أمكن، ننزل عبر مسلك، فنجد خليجاً صغيراً لنا وحدنا، خاصة في أيام الأسبوع.",
    "el-haouaria": "على بعد أربعين دقيقة شمالاً، رأس الوطن القبلي. المقاطع الرومانية المحفورة في الحجر الرملي، هجرة الطيور الجوارح في الربيع، وصقلية قبالتك.",
}
for _e in EXPERIENCES:
    _e.setdefault("texte_ar", TEXTES_AR_EXPERIENCES.get(_e["cle"], ""))
