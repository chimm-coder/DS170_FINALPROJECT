"""
SerbisyoDali - bilingual response templates (English / Cebuano-Bisaya)

Rules for this file
  * Government program names, document names, acronyms, URLs and legal references are NOT translated.
  * Wording never says a person IS eligible, qualified or approved.
  * Cebuano text is a DRAFT written without a native-speaker review. It must be reviewed
    before public release. `CEB_REVIEW_STATUS` is returned in every API response.
"""

LANGS = ("en", "ceb")
CEB_REVIEW_STATUS = "DRAFT_NEEDS_NATIVE_REVIEW"
EN_REVIEW_STATUS = "TEAM_REVIEW_PENDING"

# Official names. services.json calls SLP a "Seed Capital Grant"; the project brief says Seed Capital Fund.
PROGRAM_NAME_OVERRIDE = {
    "DSWD_SLP": "DSWD Sustainable Livelihood Program (SLP) - Seed Capital Fund",
}

BLURB = {
    "DSWD_AICS_MED": {"en": "hospital, medicine or laboratory costs", "ceb": "gasto sa ospital, tambal, o laboratoryo"},
    "DSWD_AICS_BURIAL": {"en": "funeral and burial costs", "ceb": "gasto sa lungon ug lubong"},
    "DSWD_AICS_TRANSPO": {"en": "fare to go home when stranded", "ceb": "pamasahe pauli kung na-stranded"},
    "DOLE_TUPAD": {"en": "short-term emergency work", "ceb": "mubo nga emergency nga trabaho"},
    "DSWD_SLP": {"en": "start-up capital for a small business", "ceb": "puhunan sa pagsugod sa gamay nga negosyo"},
    "CHED_TDP": {"en": "help with college costs", "ceb": "tabang sa gasto sa kolehiyo"},
    "DOLE_SPES": {"en": "short-term jobs for students and out-of-school youth",
                  "ceb": "mubo nga trabaho alang sa estudyante ug out-of-school youth"},
    "DA_RFFA": {"en": "cash help for small rice farmers", "ceb": "tabang nga kwarta alang sa gagmay nga mag-uuma ug humay"},
}

QUESTIONS = {
    "Q_NEED_TYPE": {
        "en": "What kind of help do you need? For example: a hospital or medicine bill, funeral costs, fare to go home, work, a small business, school costs, or farming.",
        "ceb": "Unsa nga klase sa tabang ang imong gikinahanglan? Pananglitan: bayranan sa ospital o tambal, gasto sa lubong, pamasahe pauli, trabaho, gamay nga negosyo, gasto sa eskwela, o pagpanguma."},
    "Q_MEDICAL_NEED": {
        "en": "Is the help for a hospital bill, medicine, or a laboratory test?",
        "ceb": "Para ba ang tabang sa bayranan sa ospital, tambal, o laboratoryo?"},
    "Q_DECEASED": {
        "en": "Did a family member pass away, and is the funeral or burial cost still unpaid?",
        "ceb": "Adunay ba miyembro sa pamilya nga namatay, ug wala pa ba mabayri ang gasto sa lubong?"},
    "Q_STRANDED": {
        "en": "Are you stranded, or do you need to travel home urgently?",
        "ceb": "Na-stranded ba ka, o kinahanglan ka mouli dayon?"},
    "Q_WORK_STATUS": {
        "en": "Did you lose your work, do you work by the day or informally, or was your income affected by a calamity?",
        "ceb": "Nawad-an ba ka ug trabaho, adlawan ba ang imong trabaho, o naapektuhan ang imong kita sa kalamidad?"},
    "Q_AGE": {"en": "How old are you?", "ceb": "Pila na ang imong edad?"},
    "Q_AGE_YOUTH": {"en": "How old are you?", "ceb": "Pila na ang imong edad?"},
    "Q_SLP_PLAN": {
        "en": "Do you plan to start or expand a small business?",
        "ceb": "Plano ba nimo nga magsugod o magpalambo ug gamay nga negosyo?"},
    "Q_ENROLLED": {
        "en": "Are you enrolled in, or already accepted to, a college or university?",
        "ceb": "Naka-enroll ba ka o na-accept na sa kolehiyo o unibersidad?"},
    "Q_STUDENT_STATUS": {
        "en": "Are you a student now, or an out-of-school youth planning to enroll?",
        "ceb": "Estudyante ka ba karon, o out-of-school youth nga plano mo-enroll?"},
    "Q_HOUSEHOLD_INCOME": {
        "en": "Is your family's combined income below the poverty line for your region? You can say if you are not sure.",
        "ceb": "Ubos ba sa poverty line sa inyong rehiyon ang kombinadong kita sa inyong pamilya? Mahimo nimong isulti kung dili ka sigurado."},
    "Q_RSBSA": {
        "en": "Are you registered in the RSBSA (Registry System for Basic Sectors in Agriculture)?",
        "ceb": "Rehistrado ba ka sa RSBSA (Registry System for Basic Sectors in Agriculture)?"},
    "Q_RICE_AREA": {
        "en": "About how many hectares of rice land do you farm?",
        "ceb": "Pila ka ektarya nga humayan ang imong gipanguma?"},
    "Q_RICE_CROP": {
        "en": "Is your farm planted with rice?",
        "ceb": "Humay ba ang gitanom sa imong uma?"},
    "Q_REGION": {
        "en": "Which city or municipality are you in? A province also works. I will use it to find the regional office in my directory.",
        "ceb": "Unsang siyudad o munisipyo ka? Mahimo pud ang probinsya. Gamiton nako kini aron pangitaon ang rehiyonal nga opisina sa akong directory."},
    "Q_OFFICE_PROGRAM": {
        "en": "Which program do you need an office for? For example: AICS (hospital, funeral or fare help), TUPAD, SPES, SLP, CHED Tulong Dunong, or RFFA.",
        "ceb": "Unsa nga programa ang imong gipangitaan ug opisina? Pananglitan: AICS (tabang sa ospital, lubong o pamasahe), TUPAD, SPES, SLP, CHED Tulong Dunong, o RFFA."},
}


# Region names are proper names, so they are the same in both languages. Taken from the `region_name`
# values in data/services.json; no region number is added where the data does not state one.
REGION_LABEL = {
    "REGION_IX": "Region IX - Zamboanga Peninsula",
    "REGION_X": "Region X - Northern Mindanao",
    "REGION_XI": "Region XI - Davao Region",
    "REGION_XII": "Region XII - SOCCSKSARGEN",
    "CARAGA": "Caraga Region",
    "BARMM": "BARMM - Bangsamoro Autonomous Region",
}

# Short program labels for the "where to start" heading (full names stay in PROGRAM_NAME_OVERRIDE / services.json).
SHORT_LABEL = {
    "DSWD_AICS_MED": "DSWD AICS (Medical)", "DSWD_AICS_BURIAL": "DSWD AICS (Funeral/Burial)",
    "DSWD_AICS_TRANSPO": "DSWD AICS (Transportation)", "DOLE_TUPAD": "DOLE TUPAD", "DOLE_SPES": "DOLE SPES",
    "DSWD_SLP": "DSWD SLP", "CHED_TDP": "CHED Tulong Dunong (TDP)", "DA_RFFA": "DA RFFA",
}

# Local first point of inquiry, by office group (see inference/office_guidance.OFFICE_GROUP).
# Offices are named by TYPE only. No local address, number or branch is ever stated.
LOCAL_POINT = {
    "CSWDO": {
        "en": "the City/Municipal Social Welfare and Development Office (CSWDO/MSWDO) of your city or municipality, usually at the city or municipal hall",
        "ceb": "ang City/Municipal Social Welfare and Development Office (CSWDO/MSWDO) sa inyong siyudad o munisipyo, kasagaran sa city o municipal hall"},
    "SLP": {
        "en": "the DSWD SLP Project Development Officer (PDO) assigned to your municipality, or the appropriate city/municipal social welfare office (CSWDO/MSWDO)",
        "ceb": "ang DSWD SLP Project Development Officer (PDO) nga nakatakda sa inyong munisipyo, o ang angay nga city/municipal social welfare office (CSWDO/MSWDO)"},
    "PESO": {
        "en": "the Public Employment Service Office (PESO) of your city or municipality, usually at the city or municipal hall",
        "ceb": "ang Public Employment Service Office (PESO) sa inyong siyudad o munisipyo, kasagaran sa city o municipal hall"},
    "HEI": {
        "en": "the scholarship or financial assistance office of the college or university where you are enrolled",
        "ceb": "ang scholarship o financial assistance office sa kolehiyo o unibersidad diin ka naka-enroll"},
    "CAO": {
        "en": "the City or Municipal Agriculture Office of your city or municipality",
        "ceb": "ang City o Municipal Agriculture Office sa inyong siyudad o munisipyo"},
}

# Short noun phrases used when a statement changed or conflicted.
FACT_LABEL = {
    "is_indigent": {"en": "your income situation", "ceb": "imong kahimtang sa kita"},
    "has_medical_emergency": {"en": "the medical need", "ceb": "ang medikal nga panginahanglan"},
    "has_deceased_dependent": {"en": "the death in the family", "ceb": "ang kamatayon sa pamilya"},
    "is_stranded_or_emergency_travel": {"en": "being stranded", "ceb": "ang pagka-stranded"},
    "is_displaced_or_underemployed": {"en": "your work situation", "ceb": "imong kahimtang sa trabaho"},
    "is_at_least_18_years_old": {"en": "your age", "ceb": "imong edad"},
    "age_between_15_and_30": {"en": "your age", "ceb": "imong edad"},
    "is_government_employee": {"en": "government employment", "ceb": "pagtrabaho sa gobyerno"},
    "is_enrolled_college_student": {"en": "your college enrollment", "ceb": "imong enrollment sa kolehiyo"},
    "is_student_or_out_of_school_youth": {"en": "your student status", "ceb": "imong kahimtang isip estudyante"},
    "is_registered_in_RSBSA": {"en": "your RSBSA registration", "ceb": "imong rehistro sa RSBSA"},
    "tills_two_hectares_or_less": {"en": "your farm size", "ceb": "gidak-on sa imong uma"},
    "farms_rice": {"en": "your crop", "ceb": "imong tanom"},
    "intends_to_start_micro_enterprise": {"en": "your business plan", "ceb": "imong plano sa negosyo"},
    "already_enjoying_full_scholarship_grant": {"en": "your scholarship", "ceb": "imong scholarship"},
}

DOC_LEVEL = {
    "required": {"en": "Required", "ceb": "Kinahanglan"},
    "may_be_required": {"en": "May be required", "ceb": "Mahimong kinahanglan"},
}

# Application instructions: English comes from rules.json; Cebuano drafts are keyed by DOCUMENT rule id.
INSTRUCTIONS_CEB = {
    "R-MED-DOC-01": "Dad-a ang mga dokumento sa inyong city/municipal social welfare office (CSWDO/MSWDO) o sa DSWD Crisis Intervention Unit alang sa interview ug assessment.",
    "R-BUR-DOC-01": "Dad-a ang mga dokumento sa inyong city/municipal social welfare office (CSWDO/MSWDO) o sa DSWD Crisis Intervention Unit.",
    "R-TRA-DOC-01": "Adtoa ang labing duol nga city/municipal social welfare office (CSWDO/MSWDO) o DSWD Crisis Intervention Unit.",
    "R-TUP-DOC-01": "Mag-rehistro pinaagi sa inyong lokal nga PESO o DOLE field office. Nagdepende ang intake sa availability sa programa sa inyong lugar.",
    "R-SLP-DOC-01": "Kontaka ang DSWD SLP Project Development Officer sa inyong munisipyo. Lahi ang proseso sa indibidwal ug sa SLP association.",
    "R-TDP-DOC-01": "Mag-apply pinaagi sa scholarship o student affairs office sa inyong eskwelahan kung bukas ang application call.",
    "R-SPE-DOC-01": "Mag-rehistro sa inyong lokal nga PESO sa panahon sa SPES intake.",
    "R-RFF-DOC-01": "Susiha ang inyong RSBSA status sa inyong City/Municipal Agriculture Office, nga mohatag usab ug tambag bahin sa iskedyul sa payout.",
}

# Message frames. {program}, {agency}, {why}, {items}, etc. are filled by the generator.
T = {
    "disclaimer": {
        "en": "SerbisyoDali gives information only. It does not decide eligibility or approve anything. The agency decides after it assesses your application.",
        "ceb": "Impormasyon lang ang gihatag sa SerbisyoDali. Dili kini mohukom sa eligibility ug dili mo-aprubar. Ang ahensya ang mohukom human nila masusi ang imong aplikasyon."},
    "greeting": {
        "en": "Hello. I can help you find which of eight government assistance programs may fit your situation. What do you need help with?",
        "ceb": "Maayong adlaw. Makatabang ko sa pagpangita kung hain sa walo ka programa sa tabang sa gobyerno ang mahimong angay sa imong kahimtang. Unsa ang imong gikinahanglan?"},
    "unsupported": {
        "en": "That is outside the programs SerbisyoDali covers (DSWD AICS, DOLE TUPAD, DSWD SLP, CHED Tulong Dunong, DOLE SPES and DA RFFA), so I cannot help with it here. Please ask the agency that handles it, or your city or municipal hall. If you also need help with a hospital bill, funeral costs, fare home, work, a business, school costs or farming, tell me.",
        "ceb": "Gawas na kini sa mga programa nga gisakop sa SerbisyoDali (DSWD AICS, DOLE TUPAD, DSWD SLP, CHED Tulong Dunong, DOLE SPES ug DA RFFA), busa dili ko makatabang ana dinhi. Pangutan-a ang ahensya nga naghimo niana, o ang inyong city o municipal hall. Kung kinahanglan pud nimo ug tabang sa bayranan sa ospital, gasto sa lubong, pamasahe pauli, trabaho, negosyo, gasto sa eskwela o pagpanguma, sultihi ko."},
    "unintelligible": {
        "en": "I could not understand that message. Could you write it again in your own words? English or Bisaya is fine, for example: \"Na-admit akong papa sa ospital\" or \"I need help with school fees.\"",
        "ceb": "Wala nako masabti ang mensahe. Mahimo ba nimo kining isulat pag-usab sa imong kaugalingong pulong? English o Bisaya pwede, pananglitan: \"Na-admit akong papa sa ospital\" o \"I need help with school fees.\""},
    "need_more": {
        "en": "I need a little more detail before I can point to a program.",
        "ceb": "Kinahanglan nako ug dugang detalye una ko makatudlo ug programa."},
    "nc_intro": {
        "en": "To check {program}, I need to ask:",
        "ceb": "Aron masusi ang {program}, may pangutan-on ko:"},
    "pm_lead": {
        "en": "{program} may fit what you described.",
        "ceb": "Ang {program} mahimong angay sa imong gihisgotan."},
    "pm_close": {
        "en": "This is not an approval. {agency} assesses each application and makes the decision.",
        "ceb": "Dili kini aprobar. Ang {agency} ang mo-assess sa matag aplikasyon ug mohukom."},
    "caution_label": {"en": "Please note:", "ceb": "Palihog timan-i:"},
    "multi_intro": {
        "en": "Your message may involve more than one program:",
        "ceb": "Ang imong mensahe mahimong may kalabotan sa lain-laing programa:"},
    "multi_item_ready": {"en": "can be explained now", "ceb": "mahimo nang ipasabot karon"},
    "multi_item_more": {"en": "needs a few more details first", "ceb": "nagkinahanglan pa ug pipila ka detalye"},
    "multi_ask": {
        "en": "Which concern would you like to start with?",
        "ceb": "Unsa nga panginahanglan ang gusto nimo unahon?"},
    "multi_not_matched": {
        "en": "I also looked at {programs}, but based on what you told me it does not appear to match.",
        "ceb": "Gisusi usab nako ang {programs}, apan base sa imong gisulti dili kini ingon nga angay."},
    "nm_lead": {
        "en": "Based on what you told me and the rules I have, {program} does not appear to match.",
        "ceb": "Base sa imong gisulti ug sa mga lagda nga anaa nako, ang {program} dili ingon nga angay."},
    "nm_provisional": {
        "en": "Part of this rule comes from sources I could not fully confirm, so please check with {agency} before deciding.",
        "ceb": "Ang usa ka bahin niini gikan sa mga tinubdan nga wala nako hingpit nga mapamatud-i, busa pangutan-a ang {agency} sa dili pa mohukom."},
    "nm_close": {
        "en": "This is not an official decision. If you have another need, tell me and I will check it.",
        "ceb": "Dili kini opisyal nga desisyon. Kung naa kay lain nga panginahanglan, sultihi ko aron masusi nako."},
    "requirements_lead": {
        "en": "Here is what is commonly asked for {program}. The agency confirms the final list.",
        "ceb": "Mao kini ang kasagarang gipangayo alang sa {program}. Ang ahensya ang mo-kumpirma sa katapusang lista."},
    "conflict_updated": {
        "en": "You said something different before about {label}, so I used your latest message.",
        "ceb": "Lahi ang imong gisulti kaniadto bahin sa {label}, busa gigamit nako ang imong pinakabag-o nga mensahe."},
    "conflict_unclear": {
        "en": "Your message said two different things about {label}. Which one is correct?",
        "ceb": "Duha ka lahi nga butang ang imong gisulti bahin sa {label}. Hain ang tama?"},
    "locate_lead": {
        "en": "Office for {program} in {region}:",
        "ceb": "Opisina alang sa {program} sa {region}:"},
    "locate_confirm": {
        "en": "Please confirm the office details before you travel, because contact information can change.",
        "ceb": "Palihog kumpirmaha ang detalye sa opisina sa dili ka mobiyahe, kay mahimong mausab ang contact information."},
    "locate_none": {
        "en": "I do not have a listed office for that region yet. Please ask your city or municipal hall.",
        "ceb": "Wala pa koy nalista nga opisina alang sa maong rehiyon. Pangutan-a ang inyong city o municipal hall."},
    "loc_ack": {
        "en": "Thank you. I noted that you are in {place} ({region}). I have not assumed any program from that.",
        "ceb": "Salamat. Gitala nako nga naa ka sa {place} ({region}). Wala ko mag-assume ug programa gikan niana."},
    "loc_changed": {
        "en": "Understood. I changed your location from {previous} ({previous_region}) to {place} ({region}).",
        "ceb": "Sabot. Gibag-o nako ang imong lokasyon gikan sa {previous} ({previous_region}) ngadto sa {place} ({region})."},
    "loc_have": {
        "en": "I have you in {place} ({region}).",
        "ceb": "Naa ka sa {place} ({region}) sumala sa akong tala."},
    "loc_conflict": {
        "en": "Your message mentions places in different regions ({places}), so I could not tell which regional office applies.",
        "ceb": "Ang imong mensahe naghisgot ug mga lugar sa lahi-lahi nga rehiyon ({places}), busa wala nako mahibaloi kung hain nga rehiyonal nga opisina ang angay."},
    "loc_ambiguous": {
        "en": "\"{name}\" could mean more than one place ({options}), so I could not tell which regional office applies.",
        "ceb": "Ang \"{name}\" mahimong magpasabot ug labaw sa usa ka lugar ({options}), busa wala nako mahibaloi kung hain nga rehiyonal nga opisina ang angay."},
    "loc_unrecognized": {
        "en": "I could not match \"{name}\" to a city or province in my Mindanao directory, so I cannot point to a regional office yet.",
        "ceb": "Wala nako matimbang ang \"{name}\" sa usa ka siyudad o probinsya sa akong Mindanao directory, busa dili pa ko makatudlo ug rehiyonal nga opisina."},
    "loc_tell_me": {
        "en": "Tell me the city or municipality you are in and I will add the office details.",
        "ceb": "Sultihi ko kung unsang siyudad o munisipyo ka ug idugang nako ang detalye sa opisina."},
    "office_head_one": {
        "en": "Where to start for {programs} ({where}):",
        "ceb": "Asa magsugod alang sa {programs} ({where}):"},
    "office_head_many": {
        "en": "Where to start ({where}):",
        "ceb": "Asa magsugod ({where}):"},
    "office_local": {
        "en": "Local first point of inquiry: {local}.",
        "ceb": "Unang lokal nga pangutan-an: {local}."},
    "office_regional": {
        "en": "Regional office: {office}. Landline: {landline}; mobile/SMS: {mobile}; email: {email}.",
        "ceb": "Rehiyonal nga opisina: {office}. Landline: {landline}; mobile/SMS: {mobile}; email: {email}."},
    "office_prefix": {"en": "{programs} - ", "ceb": "{programs} - "},
    "office_confirm": {
        "en": "I do not have the address or phone number of your local office, so please ask at your city or municipal hall. The regional office details come from SerbisyoDali's own directory and have not been checked against an official source, so please confirm them before you travel.",
        "ceb": "Wala koy address o numero sa telepono sa inyong lokal nga opisina, busa pangutan-a sa inyong city o municipal hall. Ang detalye sa rehiyonal nga opisina gikan sa kaugalingong directory sa SerbisyoDali ug wala pa matun-i batok sa opisyal nga tinubdan, busa palihog kumpirmaha una sa dili ka mobiyahe."},
    "office_confirm_school": {
        "en": "I do not have contact details for your school's office, so please ask the school. The regional office details come from SerbisyoDali's own directory and have not been checked against an official source, so please confirm them before you travel.",
        "ceb": "Wala koy contact details sa opisina sa inyong eskwelahan, busa pangutan-a ang eskwelahan. Ang detalye sa rehiyonal nga opisina gikan sa kaugalingong directory sa SerbisyoDali ug wala pa matun-i batok sa opisyal nga tinubdan, busa palihog kumpirmaha una sa dili ka mobiyahe."},
    "office_confirm_school_local_only": {
        "en": "I do not have contact details for your school's office, so please ask the school.",
        "ceb": "Wala koy contact details sa opisina sa inyong eskwelahan, busa pangutan-a ang eskwelahan."},
    "office_confirm_local_only": {
        "en": "I do not have the address or phone number of your local office, so please ask at your city or municipal hall.",
        "ceb": "Wala koy address o numero sa telepono sa inyong lokal nga opisina, busa pangutan-a sa inyong city o municipal hall."},
    "not_available": {"en": "Not available", "ceb": "Wala"},
}


def t(key, lang, **kw):
    """Fetch a template in `lang` (falls back to English) and fill its slots."""
    lang = lang if lang in LANGS else "en"
    text = T[key].get(lang) or T[key]["en"]
    return text.format(**kw) if kw else text


def question_text(qid, lang):
    q = QUESTIONS.get(qid, {})
    return q.get(lang if lang in LANGS else "en") or q.get("en", qid)
