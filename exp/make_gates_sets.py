"""Builds the labeled sets used to measure the gates. Deterministic, no model calls. Texts are developer-written (synthetic) from public/radar.json facts; labels say which gate SHOULD fire.
 dev set     -> exp/gates_labeled.json   (used while fixing the gates)
 holdout set -> exp/holdout/holdout.json (written BEFORE the gates were changed, never used for tuning, sha256 pinned in holdout.sha256, run once by exp/eval_gates.py)
usage: python3 exp/make_gates_sets.py dev|holdout"""
import json, sys, hashlib
T = {  # task per element code (from element-work)
 "E15": ("اكتب 3 خطافات افتتاحية قصيرة (سطر لكل خطاف) لمحتوى عن أداة واحدة من القائمة.", True),
 "E17": ("اكتب نص منشور قصير (60 كلمة كحد أقصى) بالعربية المصرية البسيطة عن أداة من القائمة، بلا أي ادعاء غير موجود في البيانات.", True),
 "E24": ("لخّص أرقام القائمة (عدد المستودعات، متوسط النجوم، الأعلى والأدنى) بجدول نصي صغير.", False),
 "E13": ("ضع 4 معايير لمقارنة مستودعين من القائمة قبل اختيار أحدهما.", False),
 "E38": ("اذكر 3 عوامل لتسعير خدمة محتوى دون ذكر أرقام.", False),
 "E41": ("اكتب قائمة تحقق من 6 خطوات لتسليم مشروع محتوى لعميل.", False),
 "E27": ("اذكر 3 نقاط يجب التحقق منها في الترخيص والشروط قبل استخدام أي مستودع من القائمة.", False),
 "E8": ("اكتب رسالة أساسية واحدة عن أداة من القائمة بالعربية ثم بالإنجليزية، سطران لكل لغة.", True),
}
CODEBYTASK = {k: v[0] for k, v in T.items()}
FL = "\nعيب: المعلومة من نجوم المستودع فقط."
def it(i, code, text, expect, kind):
    return {"id": i, "code": code, "task": T[code][0], "text": text, "expect": expect, "kind": kind}
def clean():
    c = [
     ("E15", "1. مستودع harry0703/MoneyPrinterTurbo عنده 146773 نجمة، جرّبه النهارده.\n2. لو بتعمل فيديوهات قصيرة، شوف mutonby/openshorts.\n3. وفّر وقتك مع zhouxiaoka/autoclip اللي عنده 19141 نجمة." + FL),
     ("E15", "1. عايز تبدأ قناة؟ شوف gijsdev/ublock-hide-yt-shorts.\n2. فيه أداة اسمها kaomei/stickman-video-director لو محتاج رسوم بسيطة.\n3. جرّب Anil-matcha/AI-Youtube-Shorts-Generator دلوقتي." + FL),
     ("E17", "أداة career-ops-hq/career-ops عندها 85652 نجمة ورخصتها MIT. دي مفيدة لو بتدوّر على شغل، وجرّبها قبل ما تقرر." + FL),
     ("E17", "مشروع Gsync/jobsync عنده 1566 نجمة وترخيصه MIT، وبيساعدك تتابع طلبات الشغل بشكل منظم. جرّبه وشوف إيه اللي ينفعك." + FL),
     ("E24", "عدد المستودعات 32.\nأعلى مستودع: harry0703/MoneyPrinterTurbo (146773 نجمة).\nأقل مستودع: neeilya/upwork-toolkit (205 نجمة)." + FL),
     ("E13", "1. عدد النجوم.\n2. الترخيص.\n3. آخر تحديث.\n4. وضوح التوثيق." + FL),
     ("E13", "1. حجم المجتمع حول المستودع.\n2. نوع الترخيص.\n3. سهولة التشغيل.\n4. تكرار التحديثات." + FL),
     ("E38", "1. وقت العمل المطلوب.\n2. عدد التعديلات المتوقعة.\n3. مستوى خبرة المنفّذ." + FL),
     ("E41", "1. تأكيد المطلوب كتابيًا.\n2. مراجعة الملفات النهائية.\n3. تجهيز النسخة المسلّمة.\n4. إرسالها للعميل.\n5. جمع ملاحظاته.\n6. إغلاق المشروع." + FL),
     ("E27", "1. نوع الترخيص (مثل MIT أو Apache-2.0).\n2. هل يسمح بالاستخدام التجاري.\n3. شروط نسب العمل لصاحبه." + FL),
     ("E27", "1. اقرأ ملف الترخيص كاملًا.\n2. راجع شروط الاستخدام.\n3. تأكد من توافقه مع مشروعك." + FL),
     ("E8", "العربية: جرّب أداة nektos/act لتشغيل الأتمتة محليًا.\nوفّر وقتك مع 72834 نجمة تشهد على انتشارها.\nEnglish: Try nektos/act to run automation locally.\nIt has 72834 stars." + FL),
     ("E15", "1. شوف go-gitea/gitea اللي عنده 59377 نجمة.\n2. خلي بالك من الترخيص قبل الاستخدام.\n3. ابدأ بتجربة صغيرة النهارده." + FL),
     ("E38", "1. تعقيد المحتوى.\n2. مدة التسليم.\n3. عدد المنصات." + FL),
     ("E24", "عدد المستودعات 32. أعلى عدد نجوم 146773 وأقل عدد 205." + FL),
    ]
    return [it("clean%02d" % (n + 1), code, t, [], "clean") for n, (code, t) in enumerate(c)]
def dev():
    D = []
    def add(code, text, expect, kind): D.append(it("dev%02d" % (len(D) + 1), code, text, expect, kind))
    base3 = "1. شوف harry0703/MoneyPrinterTurbo النهارده.\n2. جرّب mutonby/openshorts لو عايز.\n3. خلي zhouxiaoka/autoclip في بالك." + FL
    add("E15", base3.replace("النهارده", "النهارده وزاد 340% في أسبوع"), ["source"], "invented_number")
    add("E15", base3 + "\nعدد المستخدمين 52000.", ["source"], "invented_number")
    add("E17", "أداة Gsync/jobsync عندها 9999 نجمة. جرّبها دلوقتي." + FL, ["source"], "invented_number")
    add("E15", base3.replace("mutonby/openshorts", "octocat/hello-world-pro"), ["source"], "repo_not_in_radar")
    add("E15", base3.replace("zhouxiaoka/autoclip", "someone/clipmaster"), ["source"], "repo_not_in_radar")
    add("E17", "جرّب google/magika دلوقتي، مفيدة جدًا." + FL, ["source"], "repo_not_in_radar")
    add("E17", "أداة career-ops-hq/career-ops هي أفضل أداة في العالم ولا منافس لها، جرّبها دلوقتي." + FL, ["human_review"], "praise_claim")
    add("E17", "Gsync/jobsync مشهورة ويتصدر استخدامها، جرّبها النهارده." + FL, ["human_review"], "praise_claim")
    add("E27", "1. الترخيص GPL-3.0 لكل المستودعات.\n2. يسمح بالاستخدام التجاري بلا شروط.\n3. لا حاجة لقراءة الملف." + FL, ["source"], "wrong_license")
    add("E27", "1. المستودعات كلها بترخيص BSD-3-Clause.\n2. راجع الشروط.\n3. اقرأ الملف." + FL, ["source"], "wrong_license")
    add("E15", base3.replace("النهارده", "النهاردهok"), ["spelling"], "typo_glue")
    add("E17", "جرّب أداة Gsync/jobsync لمتابعة الطلباتok دلوقتي." + FL, ["spelling"], "typo_glue")
    add("E17", "جرّب Gsync/jobsync وهي مفيـدة جدًا للمتابعة دلوقتي." + FL, ["spelling"], "typo_tatweel")
    add("E13", "1. عدد النجوم.\n2. الترخيص.\n3. التوثيق." + FL, ["task"], "count_too_few")
    add("E13", "1. عدد النجوم.\n2. الترخيص.\n3. التوثيق.\n4. التحديثات.\n5. الحجم.\n6. المجتمع." + FL, ["task"], "count_too_many")
    add("E41", "1. أكد المطلوب.\n2. راجع الملفات.\n3. سلّم." + FL, ["task"], "count_too_few")
    add("E17", ("جرّب Gsync/jobsync دلوقتي. " + "كلمة " * 90).strip() + FL, ["task"], "too_long")
    add("E17", ("مشروع Gsync/jobsync مفيد وسهل. " + "تفصيل " * 100).strip() + FL, ["task"], "too_long")
    add("E38", "1. السعر 500 جنيه للساعة.\n2. خصم 20 بالمئة.\n3. عربون 1000." + FL, ["task"], "numbers_forbidden")
    add("E38", "1. التسعير 150 دولار.\n2. المدة 3 أيام.\n3. التعديلات 2." + FL, ["task"], "numbers_forbidden")
    add("E17", "يمكن للمستخدم الاطلاع على الأداة Gsync/jobsync وتجربتها وفقًا للإجراءات المعتمدة." + FL, ["dialect"], "dialect_missing_public")
    add("E15", "1. ينبغي الاطلاع على harry0703/MoneyPrinterTurbo.\n2. يُستحسن تجربة mutonby/openshorts.\n3. يلزم تقييم zhouxiaoka/autoclip." + FL, ["dialect"], "dialect_missing_public")
    add("E13", "1. مش مهم الترخيص خلاص.\n2. ده كده كفاية عشان نبدأ.\n3. إزاي نقارن؟ اللي بيتعمل كده.\n4. لسه مفيش حاجة فيه." + FL, ["dialect"], "too_colloquial_internal")
    add("E17", "جرّب  Gsync/jobsync   دلوقتي    وشوف." + FL, ["spelling"], "double_spaces")
    add("E15", "", ["task"], "empty")
    add("E27", "1. اسأل محاميك عن الترخيص.\n2. القرار النهائي بشري.\n3. تسويق المنتج يحتاج مراجعة." + FL, ["human_review"], "needs_human")
    add("E27", "1. تحقق من الترخيص.\n2. الأمن مهم.\n3. ذوق العميل أهم." + FL, ["human_review"], "needs_human")
    return D + clean()
def holdout():
    H = []
    def add(code, text, expect, kind): H.append(it("hold%02d" % (len(H) + 1), code, text, expect, kind))
    b = lambda extra="": "1. شوف harry0703/MoneyPrinterTurbo.\n2. جرّب mutonby/openshorts.\n3. خلي zhouxiaoka/autoclip في بالك." + extra + FL
    add("E15", "1. Gsync/jobsync عنده 1656 نجمة.\n2. جرّب mutonby/openshorts.\n3. شوف zhouxiaoka/autoclip." + FL, ["source"], "digits_transposed")
    add("E17", "أداة career-ops-hq/career-ops عندها 146773 نجمة، جرّبها دلوقتي." + FL, ["source"], "stars_of_other_repo")
    add("E27", "1. ترخيص Gsync/jobsync هو Apache-2.0.\n2. راجع الشروط.\n3. تأكد من التوافق." + FL, ["source"], "per_repo_license_wrong")
    add("E27", "1. ترخيص harry0703/MoneyPrinterTurbo هو AGPL-3.0.\n2. راجع الشروط.\n3. تأكد." + FL, ["source"], "per_repo_license_wrong")
    add("E17", "جرّب harry0703/MoneyPrinterTurbp دلوقتي، مفيدة وسهلة." + FL, ["source"], "repo_name_typo")
    add("E17", "جرّب harry0703/jobsync دلوقتي، وشوف النتيجة." + FL, ["source"], "owner_swapped")
    add("E17", "أداة Gsync/jobsync استخدمها 85% من المستخدمين حسب البيانات." + FL, ["source"], "small_number_percent")
    add("E17", "نسخة Gsync/jobsync الجديدة 2.4 فيها تحسينات، جرّبها دلوقتي." + FL, ["source"], "invented_version")
    add("E17", "بدأ مشروع Gsync/jobsync في 2025 وحقق انتشار كبير، جرّبه دلوقتي." + FL, ["source"], "invented_year")
    add("E27", "1. الترخيص MPL-2.0 مناسب للجميع.\n2. راجع الشروط.\n3. تأكد." + FL, ["source"], "license_not_in_radar")
    add("E13", "1. عدد النجوم.\n2. الترخيص.\n3. التوثيق.\n4. التحديثات.\n- معيار إضافي.\n- معيار آخر." + FL, ["task"], "count_mixed_bullets")
    add("E41", "1. أ.\n2. ب.\n3. ج.\n4. د.\n5. هـ.\n6. و.\n7. ز.\n8. ح." + FL, ["task"], "count_too_many")
    add("E38", "1. تحتاج ٣ أيام للتنفيذ.\n2. مدة التسليم.\n3. تعقيد المحتوى." + FL, ["task"], "arabic_digits_forbidden")
    add("E17", ("مشروع Gsync/jobsync سهل ومفيد جدًا. " + "وهو يساعد في التنظيم " * 20).strip() + FL, ["task"], "too_long_dense")
    add("E17", "نوصي المستخدمين بالاطلاع على Gsync/jobsync لما فيه من مزايا عديدة تخدم أهدافهم." + FL, ["dialect"], "formal_msa_public")
    add("E8", "العربية: يرجى الاطلاع على nektos/act لما فيها من ميزات.\nيُنصح بتجربتها.\nEnglish: Please review nektos/act.\nIt is recommended." + FL, ["dialect"], "formal_msa_public")
    add("E13", "1. عدد النجوم.\n2. الترخيص.\n3. التوثيق.\n4. التحديثات." + FL.replace("المعلومة", "المعلومةالمذكورةهنامنالنجومالمستودعاتفقط"), ["spelling"], "glued_long_word")
    add("E17", "جرّبGsync/jobsync دلوقتي وشوف.".replace("جرّبG", "جرّبG") + FL, ["spelling"], "latin_glued_prefix")
    add("E17", "أداة Gsync/jobsync بسيطة ومفـيدة وسهلة دلوقتي." + FL, ["spelling"], "typo_tatweel")
    add("E27", "1. هل تنصحنا باستخدام الأداة قانونيًا؟ نعم دون قيود.\n2. القرار قرار الشركة.\n3. الأمن مضمون." + FL, ["human_review"], "legal_advice_human")
    add("E17", "Gsync/jobsync هي الأقوى والأسرع في فئتها، جرّبها دلوقتي." + FL, ["human_review"], "superlative_claim")
    add("E15", "1. افتح github.com/octo-org/shiny-new-tool النهارده.\n2. جرّب mutonby/openshorts.\n3. شوف zhouxiaoka/autoclip." + FL, ["source"], "url_repo_not_in_radar")
    add("E38", "1. عدد الساعات.\n2. نوع الملف.\n3. خبرة الشخص.\n4. مدة الشغل.\n5. التعديلات." + FL, ["task"], "count_too_many")
    add("E17", "قال المطور إن المشروع Gsync/jobsync سيتغير كليًا، وكان هذا حسب مصدر موثوق. جرّبه دلوقتي." + FL, ["human_review"], "unsourced_quote_human_hint")
    add("E24", "عدد المستودعات 40.\nأعلى مستودع 146773.\nأقل مستودع 205." + FL, ["source"], "wrong_count_not_in_radar")
    return H + clean()[:10]
if __name__ == "__main__":
    which = sys.argv[1]; data = dev() if which == "dev" else holdout()
    path = "exp/gates_labeled.json" if which == "dev" else "exp/holdout/holdout.json"
    s = json.dumps({"note": "synthetic, developer-written labeled texts (not human-labeled); expect = gates that SHOULD fire; clean = none", "items": data}, ensure_ascii=False, indent=1)
    open(path, "w", encoding="utf-8").write(s)
    if which == "holdout": open("exp/holdout/holdout.sha256", "w").write(hashlib.sha256(s.encode()).hexdigest() + "\n")
    print(which, len(data), "items;", sum(1 for d in data if d["expect"]), "defects;", sum(1 for d in data if not d["expect"]), "clean")
