# -*- coding: utf-8 -*-
"""
Traductions de l'interface Dar Kelibia (francais / arabe / anglais).

Chaque cle donne un triplet (fr, ar, en). Les textes des maisons eux-memes
(titres, descriptions) sont saisis dans l'administration, en trois langues
quand le proprietaire le souhaite ; sinon le francais sert de repli.
"""

LANGUES = {
    "fr": {"nom": "Français", "etiquette": "FR", "direction": "ltr", "locale": "fr_TN"},
    "ar": {"nom": "العربية", "etiquette": "ع", "direction": "rtl", "locale": "ar_TN"},
    "en": {"nom": "English", "etiquette": "EN", "direction": "ltr", "locale": "en_GB"},
}
LANGUE_DEFAUT = "fr"

TEXTES = {
    # --- Marque ---
    "marque": ("Dar Kélibia", "دار قليبية", "Dar Kelibia"),
    "slogan": ("Des maisons choisies une à une, face à la mer du Cap Bon.",
               "بيوت مختارة واحداً واحداً، في مواجهة بحر الوطن القبلي.",
               "Houses chosen one by one, facing the Cap Bon sea."),
    # --- Navigation ---
    "nav_maisons": ("Les maisons", "البيوت", "Houses"),
    "nav_cote": ("La côte", "الساحل", "The coast"),
    "nav_passeport": ("Passeport Kélibia", "جواز قليبية", "Kelibia passport"),
    "nav_proprietaires": ("Propriétaires", "أصحاب البيوت", "Owners"),
    "nav_favoris": ("Mes favoris", "المفضلة", "Saved"),
    "nav_comparer": ("Comparer", "قارن", "Compare"),
    "nav_admin": ("Administration", "الإدارة", "Admin"),
    "menu": ("Menu", "القائمة", "Menu"),
    "fermer": ("Fermer", "إغلاق", "Close"),

    # --- Horloge solaire ---
    "moment_aube": ("Aube sur Kélibia", "الفجر في قليبية", "Dawn over Kelibia"),
    "moment_matin": ("Matin à Kélibia", "الصباح في قليبية", "Morning in Kelibia"),
    "moment_midi": ("Plein soleil à Kélibia", "الظهيرة في قليبية", "High noon in Kelibia"),
    "moment_dore": ("Heure dorée à Kélibia", "الساعة الذهبية في قليبية", "Golden hour in Kelibia"),
    "moment_nuit": ("Nuit sur Kélibia", "الليل في قليبية", "Night over Kelibia"),
    "lever": ("lever", "شروق", "sunrise"),
    "coucher": ("coucher", "غروب", "sunset"),
    "heure_locale": ("heure locale", "التوقيت المحلي", "local time"),

    # --- Accueil ---
    "hero_sur": ("Louer une maison à", "استأجر بيتاً في", "Rent a house in"),
    "hero_titre": ("Kélibia", "قليبية", "Kelibia"),
    "hero_texte": ("Pas une liste infinie : une trentaine de maisons visitées, décrites honnêtement, au prix affiché en dinars, tout compris.",
                   "ليست قائمة لا تنتهي: حوالي ثلاثين بيتاً زرناها ووصفناها بصدق، بسعر معروض بالدينار وشامل.",
                   "Not an endless list: around thirty houses we visited and described honestly, priced in dinars, all included."),
    "chercher_ambiance": ("Je cherche plutôt…", "أبحث عن…", "I'm after…"),
    "arrivee": ("Arrivée", "الوصول", "Check-in"),
    "depart": ("Départ", "المغادرة", "Check-out"),
    "voyageurs": ("Voyageurs", "المسافرون", "Guests"),
    "chercher": ("Voir les maisons", "اعرض البيوت", "Show houses"),
    "budget_nuit": ("Budget / nuit", "الميزانية / الليلة", "Budget / night"),
    "section_ambiances": ("Choisir par envie, pas par filtre", "اختر حسب رغبتك لا حسب الفلاتر", "Choose by mood, not by filter"),
    "section_cote": ("La côte, maison par maison", "الساحل بيتاً بيتاً", "The coast, house by house"),
    "section_cote_texte": ("De la plage de Mansoura au port, chaque maison est posée là où elle se trouve vraiment. Suivez la côte du doigt.",
                           "من شاطئ المنصورة إلى الميناء، كل بيت موضوع حيث يقع فعلاً. تتبع الساحل بإصبعك.",
                           "From Mansoura beach to the harbour, every house sits where it really is. Trace the coast with your finger."),
    "section_selection": ("Nos maisons du moment", "بيوت الموسم", "Houses of the moment"),
    "section_promesses": ("Ce qui change ici", "ما الذي يختلف هنا", "What's different here"),
    "promesse_1_t": ("Visitée, pas juste publiée", "زرناها، لا نشرناها فحسب", "Visited, not just listed"),
    "promesse_1": ("Chaque maison a été vue par quelqu'un de chez nous. La date de la dernière visite est affichée.",
                   "كل بيت رآه شخص من فريقنا. تاريخ آخر زيارة معروض.",
                   "Every house has been seen by one of us. The date of the last visit is shown."),
    "promesse_2_t": ("Le prix, c'est le prix", "السعر هو السعر", "The price is the price"),
    "promesse_2": ("Ménage, draps, taxe de séjour : tout est dans le prix affiché. Rien ne s'ajoute à la fin.",
                   "التنظيف والملاءات وضريبة الإقامة: كلها ضمن السعر المعروض. لا شيء يُضاف في النهاية.",
                   "Cleaning, linen, tourist tax: all in the displayed price. Nothing added at the end."),
    "promesse_3_t": ("Réserver comme en Tunisie", "احجز كما في تونس", "Book the Tunisian way"),
    "promesse_3": ("Un acompte par virement, D17 ou Flouci, le reste à l'arrivée. Et un humain sur WhatsApp.",
                   "تسبقة عبر تحويل أو D17 أو Flouci، والباقي عند الوصول. وشخص حقيقي على واتساب.",
                   "A deposit by transfer, D17 or Flouci, the rest on arrival. And a human on WhatsApp."),
    "promesse_4_t": ("Le carnet du propriétaire", "دفتر صاحب البيت", "The owner's notebook"),
    "promesse_4": ("Où acheter le pain, quel pêcheur appeler, à quelle heure la plage est à vous : chaque maison a son carnet.",
                   "أين تشتري الخبز، أي صياد تتصل به، متى يكون الشاطئ لك وحدك: لكل بيت دفتره.",
                   "Where to buy bread, which fisherman to call, when the beach is yours: every house has its notebook."),
    "section_journee": ("Une journée dans la maison", "يوم في البيت", "A day in the house"),
    "section_avis": ("Ils y ont dormi", "ناموا هناك", "They slept there"),
    "voir_tout": ("Voir toutes les maisons", "عرض كل البيوت", "See all houses"),

    # --- Ambiances ---
    "amb_pieds_eau": ("Les pieds dans l'eau", "أقدام في الماء", "Feet in the water"),
    "amb_pieds_eau_d": ("Moins de 3 minutes de la plage, à pied, en tongs.", "أقل من 3 دقائق إلى الشاطئ مشياً.", "Under 3 minutes to the beach, in flip-flops."),
    "amb_fort": ("Vue sur le Fort", "إطلالة على القلعة", "Fort view"),
    "amb_fort_d": ("Le Borj éclairé la nuit depuis la terrasse.", "البرج مضاء ليلاً من الشرفة.", "The lit Borj at night, from the terrace."),
    "amb_famille": ("Calme en famille", "هدوء عائلي", "Family calm"),
    "amb_famille_d": ("Jardin clos, cuisine équipée, pas de voisin fêtard.", "حديقة مسيّجة ومطبخ مجهز وبلا جيران صاخبين.", "Walled garden, full kitchen, no party neighbours."),
    "amb_amis": ("Entre amis", "بين الأصدقاء", "With friends"),
    "amb_amis_d": ("Grandes tablées, terrasse, 6 à 12 couchages.", "موائد كبيرة وشرفة و6 إلى 12 سريراً.", "Big tables, terrace, sleeps 6 to 12."),
    "amb_long": ("Long séjour", "إقامة طويلة", "Long stay"),
    "amb_long_d": ("Fibre, bureau, tarif au mois pour télétravailler face à la mer.", "ألياف بصرية ومكتب وسعر شهري للعمل عن بعد أمام البحر.", "Fibre, desk, monthly rate to work facing the sea."),
    "amb_authentique": ("Maison d'autrefois", "بيت على الطراز القديم", "Old-style house"),
    "amb_authentique_d": ("Patio, voûtes, carreaux anciens, dans la vieille ville.", "فناء وأقواس وبلاط قديم في المدينة العتيقة.", "Patio, vaults, old tiles, in the old town."),

    # --- Fiche ---
    "par_nuit": ("/ nuit", "/ الليلة", "/ night"),
    "a_partir": ("à partir de", "ابتداءً من", "from"),
    "tnd": ("DT", "د.ت", "TND"),
    "chambres": ("chambres", "غرف", "bedrooms"),
    "chambre": ("chambre", "غرفة", "bedroom"),
    "couchages": ("couchages", "أسرّة", "sleeps"),
    "sdb": ("salles de bain", "حمامات", "bathrooms"),
    "min_plage": ("min de la plage à pied", "دقيقة مشياً إلى الشاطئ", "min walk to the beach"),
    "visitee_le": ("Visitée par notre équipe le", "زارها فريقنا في", "Visited by our team on"),
    "equipements": ("Ce que vous trouverez", "ما ستجده", "What you'll find"),
    "carnet": ("Le carnet du propriétaire", "دفتر صاحب البيت", "The owner's notebook"),
    "journee_ici": ("Une journée ici", "يوم هنا", "A day here"),
    "ou_est_elle": ("Où elle se trouve", "أين تقع", "Where it is"),
    "autour": ("Autour de la maison", "حول البيت", "Around the house"),
    "a_pied": ("à pied", "مشياً", "on foot"),
    "en_voiture": ("en voiture", "بالسيارة", "by car"),
    "disponibilites": ("Disponibilités et prix", "التوفر والأسعار", "Availability and prices"),
    "legende_libre": ("libre", "متاح", "free"),
    "legende_occupe": ("réservé", "محجوز", "booked"),
    "legende_haute": ("haute saison", "موسم الذروة", "high season"),
    "reserver": ("Demander à réserver", "اطلب الحجز", "Request to book"),
    "reserver_court": ("Réserver", "احجز", "Book"),
    "ajouter_favoris": ("Garder", "احفظ", "Save"),
    "retirer_favoris": ("Gardée", "محفوظ", "Saved"),
    "comparer": ("Comparer", "قارن", "Compare"),
    "avis": ("Avis", "التقييمات", "Reviews"),
    "aucun_avis": ("Pas encore d'avis : cette maison vient d'arriver.", "لا تقييمات بعد: هذا البيت جديد.", "No reviews yet: this house just arrived."),
    "regles": ("Les règles de la maison", "قواعد البيت", "House rules"),
    "arrivee_a_partir": ("Arrivée à partir de", "الوصول ابتداءً من", "Check-in from"),
    "depart_avant": ("Départ avant", "المغادرة قبل", "Check-out before"),
    "sejour_min": ("Séjour minimum", "الحد الأدنى للإقامة", "Minimum stay"),
    "nuits": ("nuits", "ليالٍ", "nights"),
    "nuit": ("nuit", "ليلة", "night"),
    "proprietaire": ("Votre hôte", "مضيفك", "Your host"),
    "repond_en": ("répond en général en", "يرد عادةً خلال", "usually replies within"),
    "maisons_voisines": ("Maisons voisines", "بيوت مجاورة", "Nearby houses"),
    "partager": ("Partager", "شارك", "Share"),
    "copie": ("Lien copié", "تم نسخ الرابط", "Link copied"),

    # --- Recherche ---
    "resultats": ("maisons", "بيوت", "houses"),
    "resultat": ("maison", "بيت", "house"),
    "aucun_resultat": ("Aucune maison ne correspond. Élargissez les dates ou le budget.", "لا يوجد بيت مطابق. وسّع التواريخ أو الميزانية.", "No house matches. Widen the dates or the budget."),
    "trier": ("Trier", "رتّب", "Sort"),
    "tri_pertinence": ("Nos préférées", "اختياراتنا", "Our picks"),
    "tri_prix_asc": ("Prix croissant", "السعر تصاعدياً", "Price: low to high"),
    "tri_prix_desc": ("Prix décroissant", "السعر تنازلياً", "Price: high to low"),
    "tri_plage": ("Plus près de la plage", "الأقرب إلى الشاطئ", "Closest to the beach"),
    "tri_note": ("Mieux notées", "الأعلى تقييماً", "Best rated"),
    "filtres": ("Affiner", "تصفية", "Refine"),
    "quartier": ("Quartier", "الحي", "Area"),
    "tous_quartiers": ("Toute la côte", "كل الساحل", "Whole coast"),
    "liste": ("Liste", "القائمة", "List"),
    "carte": ("Côte", "الساحل", "Coast"),
    "effacer": ("Effacer", "مسح", "Clear"),
    "capacite_min": ("Au moins", "على الأقل", "At least"),
    "personnes": ("personnes", "أشخاص", "people"),

    # --- Réservation ---
    "reservation_titre": ("Demande de réservation", "طلب حجز", "Booking request"),
    "reservation_intro": ("Ce n'est pas un paiement. Vous envoyez une demande, l'hôte confirme en moins de 24 h, puis vous versez un acompte de 30 %.",
                          "هذا ليس دفعاً. ترسل طلباً، يؤكد المضيف خلال أقل من 24 ساعة، ثم تدفع تسبقة 30%.",
                          "This is not a payment. You send a request, the host confirms within 24 h, then you pay a 30% deposit."),
    "vos_dates": ("Vos dates", "تواريخك", "Your dates"),
    "vous": ("Vous", "أنت", "You"),
    "nom": ("Nom complet", "الاسم الكامل", "Full name"),
    "telephone": ("Téléphone (WhatsApp)", "الهاتف (واتساب)", "Phone (WhatsApp)"),
    "email": ("E-mail", "البريد الإلكتروني", "E-mail"),
    "message": ("Un mot pour l'hôte (facultatif)", "كلمة للمضيف (اختياري)", "A word for the host (optional)"),
    "message_aide": ("Heure d'arrivée, enfants, animaux, occasion…", "وقت الوصول، أطفال، حيوانات، مناسبة…", "Arrival time, children, pets, occasion…"),
    "recap": ("Récapitulatif", "الملخص", "Summary"),
    "total": ("Total du séjour", "مجموع الإقامة", "Stay total"),
    "acompte": ("Acompte à la confirmation (30 %)", "التسبقة عند التأكيد (30%)", "Deposit on confirmation (30%)"),
    "solde": ("Solde à l'arrivée", "الباقي عند الوصول", "Balance on arrival"),
    "tout_compris": ("Ménage, draps et taxe de séjour compris", "يشمل التنظيف والملاءات وضريبة الإقامة", "Cleaning, linen and tourist tax included"),
    "envoyer_demande": ("Envoyer la demande", "أرسل الطلب", "Send request"),
    "ou_whatsapp": ("ou directement sur WhatsApp", "أو مباشرة عبر واتساب", "or straight on WhatsApp"),
    "demande_envoyee": ("Demande envoyée", "تم إرسال الطلب", "Request sent"),
    "demande_envoyee_texte": ("Votre numéro de demande est", "رقم طلبك هو", "Your request number is"),
    "demande_suite": ("L'hôte vous répond sur WhatsApp ou par e-mail. Gardez ce numéro pour le suivi.",
                      "سيرد عليك المضيف عبر واتساب أو البريد. احتفظ بهذا الرقم للمتابعة.",
                      "The host replies on WhatsApp or by e-mail. Keep this number to follow up."),
    "suivre": ("Suivre ma demande", "تتبع طلبي", "Track my request"),
    "dates_indispo": ("Ces dates ne sont plus disponibles.", "هذه التواريخ لم تعد متاحة.", "These dates are no longer available."),
    "sejour_trop_court": ("Séjour trop court pour cette maison.", "الإقامة قصيرة جداً لهذا البيت.", "Stay too short for this house."),
    "champ_requis": ("Merci de remplir tous les champs obligatoires.", "يرجى ملء كل الحقول الإلزامية.", "Please fill in all required fields."),
    "statut_en_attente": ("En attente de l'hôte", "في انتظار المضيف", "Waiting for host"),
    "statut_confirmee": ("Confirmée", "مؤكد", "Confirmed"),
    "statut_acompte": ("Acompte reçu", "تم استلام التسبقة", "Deposit received"),
    "statut_refusee": ("Refusée", "مرفوض", "Declined"),
    "statut_annulee": ("Annulée", "ملغى", "Cancelled"),
    "statut_terminee": ("Terminée", "منتهية", "Completed"),

    # --- Favoris / comparer ---
    "favoris_titre": ("Les maisons que vous gardez", "البيوت التي حفظتها", "Houses you've saved"),
    "favoris_vide": ("Rien pour l'instant. Le petit cœur sur chaque maison les range ici, sans compte à créer.",
                     "لا شيء بعد. القلب الصغير على كل بيت يضعه هنا، دون حساب.",
                     "Nothing yet. The little heart on each house files it here, no account needed."),
    "comparer_titre": ("Côte à côte", "جنباً إلى جنب", "Side by side"),
    "comparer_vide": ("Choisissez deux ou trois maisons à comparer depuis la liste.", "اختر بيتين أو ثلاثة للمقارنة من القائمة.", "Pick two or three houses to compare from the list."),

    # --- Passeport ---
    "passeport_titre": ("Passeport Kélibia", "جواز قليبية", "Kelibia passport"),
    "passeport_intro": ("Ce qu'on fait vraiment ici, par ceux qui y vivent. Chaque maison vous dit ce qui est à côté.",
                        "ما نفعله حقاً هنا، بأقلام من يعيشون فيها. كل بيت يخبرك بما يجاوره.",
                        "What people really do here, by those who live here. Every house tells you what's next door."),
    "cote_titre": ("La côte de Kélibia", "ساحل قليبية", "The Kelibia coast"),

    # --- Propriétaires ---
    "proprio_titre": ("Vous avez une maison à Kélibia ?", "هل لديك بيت في قليبية؟", "Do you own a house in Kelibia?"),
    "proprio_intro": ("Nous venons la voir, la photographier et l'écrire. Vous gardez la main sur vos prix et votre calendrier.",
                      "نأتي لنراه ونصوره ونكتب عنه. تحتفظ بالسيطرة على أسعارك وتقويمك.",
                      "We come to see it, photograph it and write it up. You keep control of prices and calendar."),
    "proprio_commission": ("12 % par réservation, rien d'autre", "12% لكل حجز، لا شيء آخر", "12% per booking, nothing else"),
    "proprio_envoyer": ("Proposer ma maison", "اعرض بيتي", "Offer my house"),
    "adresse_maison": ("Adresse ou quartier de la maison", "عنوان البيت أو حيه", "House address or area"),
    "proprio_merci": ("Merci ! Nous vous rappelons sous 48 h pour fixer la visite.", "شكراً! سنتصل بك خلال 48 ساعة لتحديد موعد الزيارة.", "Thank you! We'll call you within 48 h to set the visit."),

    # --- Pied de page ---
    "pied_texte": ("Dar Kélibia est une petite équipe de Kélibia. Pas une plateforme : une sélection.",
                   "دار قليبية فريق صغير من قليبية. ليست منصة بل اختيار.",
                   "Dar Kelibia is a small team from Kelibia. Not a platform: a selection."),
    "contact": ("Contact", "اتصل بنا", "Contact"),
    "langue": ("Langue", "اللغة", "Language"),
    "tous_droits": ("Tous droits réservés", "جميع الحقوق محفوظة", "All rights reserved"),
    "mentions": ("Mentions légales", "إشعار قانوني", "Legal notice"),
    "a_propos": ("Qui sommes-nous", "من نحن", "About us"),

    # --- Suivi ---
    "suivi_titre": ("Suivre une demande", "تتبع طلب", "Track a request"),
    "numero_demande": ("Numéro de demande", "رقم الطلب", "Request number"),
    "suivi_intro": ("Le numéro figure dans le message reçu après l'envoi.", "الرقم موجود في الرسالة التي وصلتك بعد الإرسال.", "The number is in the message you received after sending."),
    "introuvable": ("Aucune demande avec ce numéro et ce téléphone.", "لا يوجد طلب بهذا الرقم والهاتف.", "No request with this number and phone."),
    "voir": ("Voir", "عرض", "View"),
}


def traduire(cle, langue):
    """Texte traduit, ou le francais, ou la cle brute pour reperer un oubli."""
    triplet = TEXTES.get(cle)
    if not triplet:
        return cle
    index = {"fr": 0, "ar": 1, "en": 2}.get(langue, 0)
    return triplet[index] or triplet[0]
