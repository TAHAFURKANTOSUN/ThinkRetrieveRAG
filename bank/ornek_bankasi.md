# Örnek Bankası (ThinkRetrieve)

ThinkRetrieve makalesindeki **örnek bankasının** (exemplar bank) bu sistemdeki
karşılığı. Makalede banka, değerlendirme setlerinden arındırılmış, **adım adım
çözümlü** sentetik bir korpus (NuminaMath-1.5). Burada da öyle:

- Sorular değerlendirme setinin (`benchmark/dataset.jsonl`) sorusu ya da metni
  **değil**. Aynı alanda (özel hukuk ve hukuk usulü) ama vaka tipi, farklı
  sorular.
- Her cevap bir **çözüm yolu**: İlgili hüküm → Şartlar → Uygulama → Sonuç.
  Örnekler sohbette yöntem rehberi olarak kullanılır; olgular her zaman
  getirilen belgeden alınır.
- Sayfa, belge adı ya da "KAYNAK n" atfı yok. Kanun maddesi numaraları var,
  çünkü yöntemin parçası.

Biçim: her örnek `## <kimlik> · <konu> · <zorluk>` başlığıyla başlar ve
beş alan taşır. Zorluk `kolay`, `orta` ya da `zor`.

Denetim ve yükleme:

    python tools/qa_bank.py                 # biçim + sızıntı denetimi
    python tools/qa_bank.py --embed         # + Mursit kosinüs denetimi
    python tools/qa_bank.py --load          # temiz örnekleri hafızaya yükle

Banka bir dil modeliyle hazırlandı. Yüklemeden önce bir hukukçunun gözden
geçirmesi önerilir; yürürlükteki mevzuat değişebilir. Parasal sınırlar ve
yıllık güncellenen tutarlar bilinçli olarak yazılmadı.

---

## b001 · genel_ilkeler · orta
**Soru:** Bir arsa sahibi, komşusunun evine güneş girmesin diye kendi arsasının sınırına hiçbir işine yaramayan beş metrelik bir duvar örüyor. Mülkiyet hakkını kullandığını söyleyen malikin bu davranışı hukuken korunur mu?
**İlgili hüküm:** TMK m. 2: Herkes haklarını kullanırken dürüstlük kurallarına uymak zorundadır; bir hakkın açıkça kötüye kullanılmasını hukuk düzeni korumaz.
**Şartlar:** Hak sahibinin görünüşte bir hakkı kullanması, bu kullanımın ona hiçbir meşru yarar sağlamaması ve amacın yalnızca başkasına zarar vermek olması; kötüye kullanmanın açık olması gerekir.
**Uygulama:** Malik mülkiyet hakkı kapsamında duvar örebilir; ancak duvar kendisine hiçbir fayda sağlamıyor ve tek amaç komşunun ışığını kesmekse hak açıkça kötüye kullanılmaktadır.
**Sonuç:** Bu kullanım hukuken korunmaz; komşu dürüstlük kuralına ve komşuluk hukukuna dayanarak duvarın kaldırılmasını isteyebilir.

## b002 · genel_ilkeler · kolay
**Soru:** Arkadaşına borç para verdiğini söyleyen kişi ile parayı hiç almadığını söyleyen kişi arasındaki davada, paranın verildiğini kim ispat etmek zorundadır?
**İlgili hüküm:** TMK m. 6: Kanunda aksine bir hüküm bulunmadıkça, taraflardan her biri hakkını dayandırdığı olguların varlığını ispatla yükümlüdür.
**Şartlar:** İspat yükü, olgudan lehine hak çıkaran taraftadır; kanunda özel bir karine ya da ispat yükünü değiştiren hüküm yoksa bu genel kural uygulanır.
**Uygulama:** Alacak hakkı, paranın ödünç olarak verildiği olgusuna dayanıyor; bu olgudan lehine sonuç çıkaran taraf alacaklıdır.
**Sonuç:** Paranın ödünç verildiğini alacaklı ispat etmelidir; hukuki işlemin değeri kanundaki sınırı aşıyorsa bunu kural olarak senetle ispatlaması gerekir.

## b003 · genel_ilkeler · orta
**Soru:** İkinci el bir telefonu satıcının çalıntı olduğunu bilmeden alan kişinin iyiniyetli olduğu kabul edilir mi, aksini kim ispat eder?
**İlgili hüküm:** TMK m. 3: Kanunun iyiniyete hukuki bir sonuç bağladığı durumlarda asıl olan iyiniyetin varlığıdır; durumun gereklerine göre beklenen özeni göstermeyen kişi iyiniyet iddiasında bulunamaz.
**Şartlar:** İyiniyet karine olarak varsayılır; aksini iddia eden, alıcının bildiğini ya da beklenen özeni göstermediğini ispat etmelidir. Fiyatın piyasanın çok altında olması gibi şüphe uyandıran durumlar özen eksikliğine işaret eder.
**Uygulama:** Alıcının iyiniyetli olduğu varsayılır; malik, alıcının şüpheli koşulları görmezden geldiğini ispatlarsa iyiniyet iddiası dinlenmez. Çalınan taşınırda malik, iyiniyetli kişiden de beş yıl içinde geri isteyebilir (TMK m. 989).
**Sonuç:** Alıcı iyiniyetli sayılır ve aksini malik ispat eder; ancak eşya çalıntı olduğu için malik beş yıl içinde telefonu geri isteme hakkını korur.

## b004 · genel_ilkeler · kolay
**Soru:** Kanun bir konuda "haklı sebep" ya da "durumun gerekleri" gibi ifadeler kullanıyorsa hakim kararını neye göre verir?
**İlgili hüküm:** TMK m. 4: Kanunun takdir yetkisi tanıdığı veya durumun gereklerini ya da haklı sebepleri göz önünde tutmayı emrettiği konularda hakim, hukuka ve hakkaniyete göre karar verir.
**Şartlar:** Takdir yetkisi kanunun açık atfına bağlıdır; hakim somut olayın bütün özelliklerini değerlendirir ve gerekçesini açıklar.
**Uygulama:** Haklı sebep kavramı olaydan olaya değişeceği için kanun koyucu kesin bir ölçüt vermemiş, değerlendirmeyi hakime bırakmıştır.
**Sonuç:** Hakim, somut olayın özelliklerini dikkate alarak hukuka ve hakkaniyete göre karar verir.

## b005 · genel_ilkeler · orta
**Soru:** Nüfus kaydında doğum tarihi gerçekte olduğundan iki yıl önce yazılmış bir kişi, kayıt yanlış olsa bile bu tarihe bağlı mıdır?
**İlgili hüküm:** TMK m. 7: Resmi sicil ve senetler, belgeledikleri olguların doğruluğuna kanıt oluşturur; bunların doğru olmadığı ispat edilebilir.
**Şartlar:** Kayıt aksi ispatlanana kadar doğru kabul edilir; aksini ispat yükü kaydın yanlış olduğunu iddia edendedir ve kaydın değişmesi için mahkeme kararı gerekir.
**Uygulama:** Kişi, gerçek doğum tarihini delillerle ispatlayarak nüfus kaydının düzeltilmesi davası açabilir; karar kesinleşene kadar resmi kayıt geçerliliğini korur.
**Sonuç:** Kayıt düzeltilinceye kadar geçerlidir; kişi yanlışlığı ispatlayıp mahkeme kararıyla kaydı düzelttirebilir.

## b006 · genel_ilkeler · orta
**Soru:** Bir sözleşme eski kanun yürürlükteyken yapılmış, uyuşmazlık ise yeni kanun yürürlüğe girdikten sonra çıkmış. Hakim hangi kanunu uygular?
**İlgili hüküm:** Kanunların geriye yürümezliği ilkesi: Kural olarak bir hukuki işlem, yapıldığı tarihte yürürlükte olan kanuna tabidir; istisnalar yeni kanunun geçiş hükümlerinde gösterilir.
**Şartlar:** Önce yeni kanunun yürürlük ve uygulama kanununa bakılır; kamu düzenine ilişkin hükümler ile yürürlükten sonra doğan sonuçlar için özel kurallar olabilir.
**Uygulama:** Sözleşmenin kurulması ve geçerliliği eski kanuna göre değerlendirilir; geçiş hükümleri yeni kanunun belirli sonuçlara uygulanmasını öngörüyorsa o sonuçlar için yeni kanun esas alınır.
**Sonuç:** Kural olarak sözleşmenin yapıldığı tarihteki kanun uygulanır; yeni kanunun uygulanması ancak geçiş hükümlerindeki istisnalarla mümkündür.

## b007 · kisiler · kolay
**Soru:** On yedi yaşında evlenen bir kişi, on sekiz yaşını doldurmadan kendi adına kira sözleşmesi imzalayabilir mi?
**İlgili hüküm:** TMK m. 11: Erginlik on sekiz yaşın doldurulmasıyla başlar; evlenme kişiyi ergin kılar.
**Şartlar:** Fiil ehliyeti için ergin olmak, ayırt etme gücüne sahip olmak ve kısıtlı olmamak gerekir (TMK m. 10). Evlenmeyle kazanılan erginlik evlilik sona erse de devam eder.
**Uygulama:** Kişi evlenmekle ergin olmuştur; ayırt etme gücüne sahip ve kısıtlı değilse tam fiil ehliyetine sahiptir.
**Sonuç:** Evet; evlenmeyle ergin olduğu için kira sözleşmesini tek başına geçerli olarak imzalayabilir.

## b008 · kisiler · orta
**Soru:** Ayırt etme gücüne sahip on altı yaşındaki bir genç, ailesinin haberi olmadan taksitle pahalı bir dizüstü bilgisayar satın alıyor. Bu sözleşme geçerli midir?
**İlgili hüküm:** TMK m. 16: Ayırt etme gücüne sahip küçükler, yasal temsilcilerinin rızası olmadıkça kendi işlemleriyle borç altına giremezler; karşılıksız kazanmalar ve kişiye sıkı sıkıya bağlı hakların kullanılması için rıza gerekmez.
**Şartlar:** İşlem borç doğuruyorsa yasal temsilcinin önceden izni ya da sonradan onayı gerekir; onay verilinceye kadar işlem askıdadır.
**Uygulama:** Taksitli satış gence borç yüklediği için velinin rızası gerekir. Veli onaylarsa sözleşme baştan itibaren geçerli olur; onaylamazsa taraflar aldıklarını iade eder.
**Sonuç:** Sözleşme veli onay verinceye kadar askıdadır; veli onaylamazsa hüküm doğurmaz ve edimler geri verilir.

## b009 · kisiler · zor
**Soru:** Ayırt etme gücü bulunmayan bir akıl hastası bir sözleşme imzalıyor ve aynı gün bir dükkânın vitrinini kırarak zarar veriyor. Sözleşmenin ve verilen zararın hukuki sonucu nedir?
**İlgili hüküm:** TMK m. 15: Ayırt etme gücü bulunmayan kişinin fiilleri, kanunda gösterilen ayrık durumlar dışında hukuki sonuç doğurmaz. TBK m. 65: Ayırt etme gücünden yoksun kişinin verdiği zararın, hakkaniyet gerektiriyorsa kısmen veya tamamen giderilmesine karar verilebilir.
**Şartlar:** Sözleşme için ayırt etme gücünün işlem anında bulunmaması yeterlidir. Hakkaniyet sorumluluğu için zarar verenin ve zarar görenin ekonomik durumu gibi koşullar birlikte değerlendirilir.
**Uygulama:** Sözleşme kesin hükümsüzdür, sonradan onayla da geçerli hale gelmez. Vitrin zararı bakımından kusur aranamaz; ancak hakim, hastanın mali durumu iyi, dükkân sahibinin durumu zayıfsa hakkaniyet gereği tazminata hükmedebilir.
**Sonuç:** Sözleşme hiçbir hüküm doğurmaz; zararın ise hakkaniyet gerektirdiği ölçüde kısmen veya tamamen ödenmesine karar verilebilir.

## b010 · kisiler · orta
**Soru:** Babası öldüğünde annesinin rahminde olan bir çocuk, babasının mirasından pay alabilir mi?
**İlgili hüküm:** TMK m. 28: Kişilik, çocuğun sağ olarak tamamıyla doğduğu anda başlar; çocuk hak ehliyetini sağ doğmak koşuluyla ana rahmine düştüğü andan itibaren kazanır. TMK m. 582: Mirasçı olabilmek için mirasın açıldığı anda sağ olmak gerekir; cenin sağ doğmak koşuluyla mirasçı olur.
**Şartlar:** Çocuğun sağ ve tam olarak doğması gerekir; ölü doğarsa hiç hak ehliyeti kazanmamış sayılır.
**Uygulama:** Mirasın açıldığı anda cenin olan çocuk sağ doğarsa yasal mirasçı sıfatını kazanır; bu nedenle mirasın paylaşımı doğuma kadar ertelenir.
**Sonuç:** Evet; sağ doğmak koşuluyla yasal mirasçıdır ve paylaşma doğumdan sonra yapılır.

## b011 · kisiler · zor
**Soru:** Bir balıkçı fırtınada denize açıldıktan sonra kayboluyor, cesedi bulunamıyor. Ailesi ne zaman ve hangi yolla onun ölümüne bağlı hakları kullanabilir?
**İlgili hüküm:** TMK m. 32-33: Ölüm tehlikesi içinde kaybolan kişinin ölümü büyük olasılıksa mahkeme, ilgililerin istemiyle gaipliğine karar verebilir. Cesedi bulunamasa bile ölüme kesin gözüyle bakılan durumlarda ise ölüm gerçekleşmiş sayılır (ölüm karinesi).
**Şartlar:** Gaiplik kararı ölüm tehlikesinden en az bir yıl, haber alınamamada son haberden en az beş yıl sonra istenebilir. Ölüm karinesi için ölümün kesin denebilecek ölçüde açık olması gerekir.
**Uygulama:** Fırtınada kaybolmak bir ölüm tehlikesidir; tekne parçalanmış ve kurtulma ihtimali kalmamışsa ölüm karinesi uygulanabilir, aksi halde aile olaydan bir yıl sonra gaiplik kararı isteyebilir.
**Sonuç:** Ölüm kesinse ölüm karinesiyle, değilse olaydan en az bir yıl sonra alınacak gaiplik kararıyla aile ölüme bağlı hakları kullanabilir.

## b012 · kisiler · orta
**Soru:** Ankara'daki ailesinin yanından ayrılıp üniversite için dört yıllığına İzmir'de yurtta kalan öğrencinin yerleşim yeri neresidir?
**İlgili hüküm:** TMK m. 19-20: Yerleşim yeri, bir kimsenin sürekli kalma niyetiyle oturduğu yerdir. Eğitim veya öğretim amacıyla bir yerde bulunmak orada yerleşim yeri edinme sonucunu doğurmaz; yenisi edinilmedikçe önceki yerleşim yeri devam eder.
**Şartlar:** Yerleşim yeri için hem fiilen oturma hem de sürekli kalma niyeti gerekir; bir kişinin aynı anda birden çok yerleşim yeri olamaz.
**Uygulama:** Öğrencinin İzmir'de bulunması eğitim amaçlıdır; sürekli kalma niyetini gösteren başka bir olgu yoksa yerleşim yeri değişmemiştir.
**Sonuç:** Öğrencinin yerleşim yeri Ankara'da devam eder; genel yetki kuralına göre ona karşı açılacak dava kural olarak Ankara'da açılır.

## b013 · kisiler · orta
**Soru:** Bir dergi, ünlü olmayan bir kişinin izni olmadan çekilmiş fotoğrafını alay eden bir başlıkla yayımlıyor. Kişi hangi davaları açabilir?
**İlgili hüküm:** TMK m. 24-25: Hukuka aykırı olarak kişilik hakkı saldırıya uğrayan kişi saldırının önlenmesini, durdurulmasını ve hukuka aykırılığın tespitini isteyebilir; maddi ve manevi tazminat hakları saklıdır (TBK m. 58).
**Şartlar:** Saldırı, kişinin rızası, üstün nitelikte özel veya kamusal yarar ya da kanunun verdiği yetki ile haklı kılınmamış olmalıdır. Dava davacının veya davalının yerleşim yeri mahkemesinde açılabilir.
**Uygulama:** Kişi tanınmış biri değil, fotoğrafın yayımlanmasında üstün bir kamu yararı yok ve rıza alınmamış; saldırı hukuka aykırıdır.
**Sonuç:** Kişi saldırının durdurulmasını, hukuka aykırılığın tespitini ve kararın yayımlanmasını isteyebilir; ayrıca manevi tazminat ve varsa maddi tazminat talep edebilir.

## b014 · kisiler · kolay
**Soru:** İki kişi arasında yapılan, taraflardan birinin hayatı boyunca hiç evlenmeyeceğini taahhüt ettiği sözleşme geçerli midir?
**İlgili hüküm:** TMK m. 23: Kimse hak ve fiil ehliyetlerinden kısmen de olsa vazgeçemez; kimse özgürlüklerinden vazgeçemez veya onları hukuka ya da ahlaka aykırı olarak sınırlayamaz.
**Şartlar:** Kişiliğin korunmasına ilişkin bu kural emredicidir; tarafların rızası aşırı sınırlamayı geçerli kılmaz.
**Uygulama:** Evlenme özgürlüğünü ömür boyu ortadan kaldıran bir taahhüt kişinin özgürlüğünü aşırı biçimde sınırlar.
**Sonuç:** Sözleşme geçersizdir; taahhüt eden kişi istediği zaman evlenebilir ve bu nedenle tazminat da ödemez.

## b015 · kisiler · orta
**Soru:** Adı nedeniyle sürekli alay konusu olan bir kişi adını nasıl değiştirebilir, bu karara kimler itiraz edebilir?
**İlgili hüküm:** TMK m. 27: Adın değiştirilmesi haklı sebeplere dayanarak hakimden istenebilir; değiştirmeden zarar gören kişi, öğrendiği tarihten başlayarak bir yıl içinde karara itiraz edebilir.
**Şartlar:** Değiştirme isteği haklı bir sebebe dayanmalıdır; adın gülünç olması, kişiyi sürekli rahatsız etmesi gibi durumlar haklı sebep kabul edilir.
**Uygulama:** Kişi yerleşim yeri mahkemesine ad değiştirme davası açar; mahkeme haklı sebebi kabul ederse karar nüfus kaydına işlenir.
**Sonuç:** Haklı sebebe dayanan dava ile ad değiştirilebilir; değişiklikten zarar gören kişi öğrendiği tarihten itibaren bir yıl içinde itiraz edebilir.

## b016 · kisiler · kolay
**Soru:** Altı arkadaş bir doğa koruma derneği kurmak istiyor. Bu sayı dernek kurmak için yeterli midir ve dernek tüzel kişiliği ne zaman kazanır?
**İlgili hüküm:** TMK m. 56: Dernek, kazanç paylaşma dışında belirli ve ortak bir amacı gerçekleştirmek için en az yedi gerçek veya tüzel kişinin bilgi ve çalışmalarını sürekli olarak birleştirmesiyle oluşan kişi topluluğudur. TMK m. 59: Dernek, kuruluş bildirimi ve tüzüğün yetkili mercie verilmesiyle tüzel kişilik kazanır.
**Şartlar:** En az yedi kurucu, kazanç paylaşma dışı ortak amaç, tüzük ve kuruluş bildirimi gerekir.
**Uygulama:** Altı kişi kanundaki asgari sayıya ulaşmıyor; bir kurucu daha katılırsa tüzük ve bildirimin mülki idare amirliğine verilmesiyle dernek kurulmuş olur.
**Sonuç:** Altı kişi yetmez; en az yedi kurucuyla ve kuruluş bildiriminin verilmesiyle dernek tüzel kişilik kazanır.

## b017 · kisiler · orta
**Soru:** Ölümünden sonra malvarlığıyla öğrencilere burs veren bir kuruluş oluşturmak isteyen bir kişi bunu nasıl yapabilir?
**İlgili hüküm:** TMK m. 101-103: Vakıf, gerçek veya tüzel kişilerin yeterli mal ve hakları belirli ve sürekli bir amaca özgülemesiyle oluşan tüzel kişiliğe sahip mal topluluğudur; resmi senetle veya ölüme bağlı tasarrufla kurulur ve yerleşim yeri mahkemesinin siciline tescil ile tüzel kişilik kazanır.
**Şartlar:** Amacın belirli ve sürekli, özgülenen malların amaca yetecek ölçüde olması gerekir; kanuna, ahlaka veya kamu düzenine aykırı amaçla vakıf kurulamaz.
**Uygulama:** Kişi vasiyetnameyle malvarlığını burs amacına özgüleyebilir; ölümünden sonra vasiyetname açılır ve vakfın tescili için mahkemeye başvurulur.
**Sonuç:** Ölüme bağlı tasarrufla vakıf kurabilir; vakıf mahkemenin siciline tescil edildiğinde tüzel kişilik kazanır.

## b018 · aile · kolay
**Soru:** On altı yaşındaki bir genç evlenmek istiyor. Bu mümkün müdür, hangi koşullar gerekir?
**İlgili hüküm:** TMK m. 124: Erkek veya kadın on yedi yaşını doldurmadıkça evlenemez; hakim olağanüstü durumlarda ve pek önemli bir sebeple on altı yaşını doldurmuş kişinin evlenmesine izin verebilir.
**Şartlar:** On altı yaşın doldurulmuş olması, olağanüstü durum ve pek önemli sebep bulunması, hakimin izni gerekir; hakim karar vermeden önce olanak ölçüsünde ana-baba veya vasiyi dinler.
**Uygulama:** Genç on altı yaşını doldurmuş olsa da evlenebilmesi için mahkemeye başvurup pek önemli sebebi göstermesi gerekir; yasal temsilcinin izni de aranır.
**Sonuç:** Kural olarak evlenemez; ancak olağanüstü durumda ve pek önemli sebeple hakim izin verirse evlenebilir.

## b019 · aile · orta
**Soru:** Nişan bozulduktan sonra erkek taraf, nişanlısına taktığı altın bilezikleri ve verdiği pahalı saati geri istiyor. Bunu ne kadar süre içinde ve hangi şartla isteyebilir?
**İlgili hüküm:** TMK m. 122-123: Nişanlılar birbirlerine verdikleri alışılmışın dışındaki hediyeleri nişanın evlenme dışındaki bir sebeple sona ermesi halinde geri isteyebilir; nişanlanmadan doğan davalar nişanın sona ermesinden başlayarak bir yıl geçmekle zamanaşımına uğrar.
**Şartlar:** Hediye olağan küçük hediyelerden değil, alışılmışın dışında değerli bir hediye olmalıdır; nişan ölüm dışında bir nedenle sona ermelidir.
**Uygulama:** Altın bilezikler ve pahalı saat alışılmışın dışındaki hediyelerdir; nişan bozulduğu için geri istenebilir, aynen mevcut değilse sebepsiz zenginleşme hükümlerine göre değeri istenir.
**Sonuç:** Nişanın bozulmasından itibaren bir yıl içinde dava açarak bu hediyeleri geri isteyebilir.

## b020 · aile · orta
**Soru:** Eşinin aldattığını yedi ay önce öğrenen ve o zamandan beri sessiz kalan kişi, şimdi zina sebebiyle boşanma davası açabilir mi?
**İlgili hüküm:** TMK m. 161: Eşlerden biri zina ederse diğer eş boşanma davası açabilir; dava hakkı, boşanma sebebinin öğrenilmesinden başlayarak altı ay ve her halde zinadan itibaren beş yıl geçmekle düşer; affeden tarafın dava hakkı yoktur.
**Şartlar:** Altı aylık ve beş yıllık süreler hak düşürücüdür ve hakim tarafından kendiliğinden gözetilir; affın açık veya örtülü olması mümkündür.
**Uygulama:** Öğrenmeden itibaren yedi ay geçmiş olduğu için zinaya dayalı özel boşanma sebebiyle dava açma hakkı düşmüştür.
**Sonuç:** Zina sebebiyle dava açamaz; ancak koşulları varsa evlilik birliğinin temelinden sarsılması genel sebebine dayanarak boşanma davası açabilir.

## b021 · aile · orta
**Soru:** Sekiz aydır evli olan ve boşanma konusunda her şeyde anlaşan bir çift anlaşmalı boşanabilir mi?
**İlgili hüküm:** TMK m. 166/3: Evlilik en az bir yıl sürmüşse, eşlerin birlikte başvurması veya bir eşin diğerinin davasını kabul etmesi halinde evlilik birliği temelinden sarsılmış sayılır; hakim tarafları bizzat dinler ve mali sonuçlar ile çocukların durumu hakkındaki anlaşmayı uygun bulmalıdır.
**Şartlar:** Evliliğin en az bir yıl sürmüş olması, eşlerin birlikte başvurusu veya kabul, hakimin tarafları bizzat dinlemesi ve anlaşmayı uygun bulması gerekir.
**Uygulama:** Evlilik bir yılı doldurmadığı için anlaşmalı boşanmanın ilk şartı gerçekleşmemiştir.
**Sonuç:** Anlaşmalı boşanma yapılamaz; çift ya bir yılın dolmasını bekler ya da evlilik birliğinin temelinden sarsıldığını ispatlayarak çekişmeli boşanma davası açar.

## b022 · aile · zor
**Soru:** Eşini dört aydır haklı bir sebep olmadan terk etmiş bir kişiye karşı terk sebebiyle boşanma yolu hangi aşamalardan geçer?
**İlgili hüküm:** TMK m. 164: Eşlerden biri evlilik birliğinden doğan yükümlülükleri yerine getirmemek amacıyla diğerini terk ederse ve ayrılık en az altı ay sürmüş ve devam ediyorsa terk edilen eş boşanma davası açabilir.
**Şartlar:** Terk edilen eşin istemiyle hakim veya noter, terk edene iki ay içinde ortak konuta dönmesi için ihtar yapar; ihtar terkin dördüncü ayı dolmadan istenemez, dava da ihtardan iki ay geçmedikçe açılamaz.
**Uygulama:** Dördüncü ay dolmuş olduğu için ihtar istenebilir; ihtarın tebliğinden sonra iki ay içinde dönülmezse ve toplam ayrılık altı ayı bulmuşsa dava açılabilir.
**Sonuç:** Önce ihtar istenir, ihtardan iki ay geçip terk edilen eş dönmezse ve ayrılık altı ayı doldurmuşsa terk sebebiyle boşanma davası açılır.

## b023 · aile · orta
**Soru:** İstanbul'da birlikte yaşayan eşlerden biri altı ay önce Bursa'ya taşınmış. Boşanma davası hangi mahkemede açılabilir?
**İlgili hüküm:** TMK m. 168: Boşanma veya ayrılık davalarında yetkili mahkeme, eşlerden birinin yerleşim yeri veya davadan önce son altı aydan beri birlikte oturdukları yer mahkemesidir. Görevli mahkeme aile mahkemesidir.
**Şartlar:** Seçimlik yetki davacıya aittir; aile mahkemesi kurulmamış yerlerde asliye hukuk mahkemesi aile mahkemesi sıfatıyla bakar.
**Uygulama:** Eşlerin yerleşim yerleri İstanbul ve Bursa'dır; son altı ayda birlikte oturdukları bir yer olmadığından bu seçenek kullanılamaz.
**Sonuç:** Dava İstanbul ya da Bursa aile mahkemesinde açılabilir.

## b024 · aile · zor
**Soru:** Eşler on yıllık evlilik sırasında maaşlarıyla bir daire almış, kadının babasından miras kalan bir arsa da var. Boşanmada bu mallar nasıl paylaşılır?
**İlgili hüküm:** TMK m. 202, 219-220, 236: Yasal mal rejimi edinilmiş mallara katılmadır. Çalışma karşılığı edinimler edinilmiş mal, miras yoluyla kazanılan mallar kişisel maldır; her eş diğerinin edinilmiş mallarının artık değerinin yarısı üzerinde katılma alacağı hakkına sahiptir.
**Şartlar:** Eşler aksine bir mal rejimi sözleşmesi yapmamış olmalıdır; mal rejimi boşanma davasının açıldığı tarihte sona ermiş sayılır.
**Uygulama:** Maaşla alınan daire edinilmiş maldır ve artık değeri eşler arasında yarı yarıya paylaştırılır. Babadan miras kalan arsa kadının kişisel malıdır ve tasfiyeye girmez.
**Sonuç:** Daire bakımından diğer eş artık değerin yarısını katılma alacağı olarak isteyebilir; mirasla gelen arsa ise yalnızca kadına kalır.

## b025 · aile · orta
**Soru:** Boşanmada çocuğun velayeti annede kalıyor. Babanın çocuğa karşı hak ve yükümlülükleri nelerdir?
**İlgili hüküm:** TMK m. 182: Hakim boşanmada ana ve babanın hakları ile çocuğun yararını gözeterek velayeti düzenler; velayet kendisine verilmeyen eş ile çocuk arasındaki kişisel ilişkiyi belirler ve o eşin çocuğun giderlerine katılma payını (iştirak nafakası) tespit eder.
**Şartlar:** Kararlar çocuğun üstün yararına göre verilir; koşullar değişirse hakim düzenlemeleri değiştirebilir.
**Uygulama:** Velayet annede olsa da babayla çocuk arasında düzenli görüşme günleri belirlenir; baba gücü oranında çocuğun bakım ve eğitim giderlerine iştirak nafakasıyla katılır.
**Sonuç:** Baba çocuğuyla kişisel ilişki kurma hakkına sahiptir ve gücü oranında iştirak nafakası ödemekle yükümlüdür.

## b026 · aile · orta
**Soru:** Boşanma davası süresince ve boşanmadan sonra eşlerden birine hangi tür nafakalar bağlanabilir?
**İlgili hüküm:** TMK m. 169: Dava süresince hakim eşlerin geçimine ilişkin geçici önlemleri (tedbir nafakası) kendiliğinden alır. TMK m. 175: Boşanma yüzünden yoksulluğa düşecek taraf, kusuru daha ağır olmamak koşuluyla diğerinden yoksulluk nafakası isteyebilir.
**Şartlar:** Tedbir nafakası için talep şart değildir; yoksulluk nafakası için talep, boşanmayla yoksulluğa düşme ve istenenden daha ağır kusurlu olmama gerekir.
**Uygulama:** Davalı eş dava süresince geçimini sağlayamıyorsa tedbir nafakası alır; boşanma sonrasında yoksulluğa düşecekse ve kusuru daha ağır değilse yoksulluk nafakası talep eder.
**Sonuç:** Dava süresince tedbir nafakası, boşanmadan sonra koşulları varsa yoksulluk nafakası bağlanabilir; çocuk için ayrıca iştirak nafakası söz konusudur.

## b027 · aile · orta
**Soru:** Bir erkek, eşinin doğurduğu çocuğun kendisinden olmadığını çocuk üç yaşındayken öğreniyor. Soybağını reddetmek için ne kadar süresi vardır?
**İlgili hüküm:** TMK m. 289: Koca, doğumu ve baba olmadığını öğrendiği tarihten başlayarak bir yıl içinde ve her halde doğumdan başlayarak beş yıl içinde soybağının reddi davası açar; çocuk ise ergin olmasından başlayarak bir yıl içinde dava açabilir.
**Şartlar:** Süreler hak düşürücüdür ve hakim tarafından kendiliğinden gözetilir; dava çocuğa ve anaya karşı açılır.
**Uygulama:** Koca baba olmadığını şimdi öğrenmiştir; öğrenmeden itibaren bir yıl içinde ve çocuk beş yaşına gelmeden dava açması gerekir.
**Sonuç:** Öğrendiği tarihten itibaren bir yıl içinde, her halde doğumdan itibaren beş yıl dolmadan soybağının reddi davası açabilir.

## b028 · aile · orta
**Soru:** Yirmi altı yaşında, iki yıldır evli bir çift küçük bir çocuğu birlikte evlat edinmek istiyor. Bu mümkün müdür?
**İlgili hüküm:** TMK m. 305-308: Ergin olmayan bir çocuğu evlat edinmek için çocuğa en az bir yıl bakılmış ve eğitilmiş olması gerekir. Eşler ancak birlikte evlat edinebilir; bunun için en az beş yıldır evli olmaları veya otuz yaşını doldurmuş olmaları gerekir. Evlat edinen ile evlatlık arasında en az on sekiz yaş fark bulunmalıdır.
**Şartlar:** Birlikte evlat edinme için beş yıllık evlilik ya da otuz yaş şartlarından biri, bir yıllık bakım süresi ve yaş farkı birlikte aranır; evlatlığın yararı esastır.
**Uygulama:** Eşler iki yıldır evli ve her ikisi de otuz yaşın altında; birlikte evlat edinme şartlarından hiçbirini karşılamıyorlar.
**Sonuç:** Şu an birlikte evlat edinemezler; evliliğin beşinci yılını ya da otuz yaşı doldurmaları ve en az bir yıllık bakım süresini tamamlamaları gerekir.

## b029 · miras · orta
**Soru:** Ölen kişi geride eşini ve iki çocuğunu bırakmış, mirası 1.200.000 TL. Vasiyetname yoksa herkes ne kadar alır?
**İlgili hüküm:** TMK m. 495 ve 499: Mirasbırakanın altsoyu birinci derecede yasal mirasçıdır ve eşit paylarla mirasçı olur. Sağ kalan eş, altsoyla birlikte mirasçı olursa mirasın dörtte birini alır.
**Şartlar:** Geçerli bir ölüme bağlı tasarruf bulunmamalı ve mirasçılar mirası reddetmemiş olmalıdır.
**Uygulama:** Eşin payı 1.200.000 TL'nin dörtte biri, yani 300.000 TL'dir. Kalan 900.000 TL iki çocuk arasında eşit bölünür ve her biri 450.000 TL alır.
**Sonuç:** Eş 300.000 TL, çocukların her biri 450.000 TL alır.

## b030 · miras · zor
**Soru:** Çocuğu olmayan bir kişi ölüyor; geride eşi, annesi ve tek kardeşi kalıyor, babası daha önce ölmüş. Miras nasıl paylaşılır?
**İlgili hüküm:** TMK m. 496 ve 499: Altsoyu bulunmayan mirasbırakanın mirasçıları ana ve babasıdır; önce ölen ana veya babanın payı kendi altsoyuna geçer. Sağ kalan eş, ana-baba zümresiyle birlikte mirasçı olursa mirasın yarısını alır.
**Şartlar:** Altsoy bulunmamalıdır; önce ölen babanın payına onun altsoyu (mirasbırakanın kardeşi) halef olur.
**Uygulama:** Eş mirasın yarısını alır. Kalan yarı ana ve baba arasında eşit bölünür: anne dörtte bir alır, ölmüş babanın dörtte birlik payı ise kardeşe geçer.
**Sonuç:** Eş 1/2, anne 1/4, kardeş (babanın payına halef olarak) 1/4 alır.

## b031 · miras · zor
**Soru:** Eşi ölmüş, iki çocuğu olan bir kişi bütün mallarını vasiyetnameyle bir derneğe bırakıyor. Çocuklar ne yapabilir?
**İlgili hüküm:** TMK m. 506 ve 560: Altsoyun saklı payı yasal miras payının yarısıdır. Mirasbırakan tasarruf yetkisini aşarsa saklı paylı mirasçılar tenkis davası açabilir.
**Şartlar:** Tenkis davası, mirasçının saklı payının zedelendiğini öğrendiği tarihten başlayarak bir yıl ve her halde vasiyetnamenin açılmasından itibaren on yıl içinde açılmalıdır (TMK m. 571).
**Uygulama:** Her çocuğun yasal payı 1/2, saklı payı bunun yarısı yani 1/4'tür. İki çocuğun saklı payları toplamı mirasın yarısıdır; mirasbırakan ancak kalan yarı üzerinde serbestçe tasarruf edebilirdi.
**Sonuç:** Çocuklar tenkis davası açarak her biri mirasın dörtte birini alabilir; derneğe yapılan vasiyet mirasın yarısına indirilir.

## b032 · miras · orta
**Soru:** Babası öldükten sonra çok borcu olduğunu öğrenen bir oğul mirası reddetmek istiyor. Bunu ne zamana kadar ve nereye başvurarak yapabilir?
**İlgili hüküm:** TMK m. 605-609: Yasal ve atanmış mirasçılar mirası reddedebilir; ret süresi üç aydır ve yasal mirasçılar için mirasbırakanın ölümünü öğrendikleri tarihten başlar. Ret, sulh hakimine sözlü veya yazılı beyanla yapılır.
**Şartlar:** Ret kayıtsız ve şartsız olmalıdır; mirasçı süresi içinde reddetmez veya terekeye mirasçı sıfatıyla el koyarsa mirası kayıtsız şartsız kazanmış olur (TMK m. 610).
**Uygulama:** Oğul babasının ölümünü öğrendiği tarihten itibaren üç ay içinde sulh hukuk mahkemesine ret beyanında bulunmalı ve bu süre içinde terekeden mal satmak gibi işlemler yapmamalıdır.
**Sonuç:** Ölümü öğrendiği tarihten itibaren üç ay içinde sulh hukuk mahkemesine beyanla mirası reddedebilir.

## b033 · miras · zor
**Soru:** Mirası reddetme süresini kaçıran mirasçılar, mirasbırakanın ölüm tarihinde borca batık olduğunu ileri sürerek borçlardan kurtulabilir mi?
**İlgili hüküm:** TMK m. 605/2: Ölüm tarihinde mirasbırakanın ödemeden aciz olduğu açıkça belli veya resmen tespit edilmişse miras reddedilmiş sayılır.
**Şartlar:** Borca batıklığın ölüm tarihi itibarıyla, açıkça belli veya resmen tespit edilmiş olması gerekir; mirasçıların terekeye mirasçı sıfatıyla el koymamış olması aranır.
**Uygulama:** Üç aylık ret süresi geçmiş olsa da mirasçılar, terekenin ölüm tarihinde borca batık olduğunun tespiti için dava açabilir; bu tespit davası ret süresine bağlı değildir.
**Sonuç:** Borca batıklık ispatlanırsa miras reddedilmiş sayılır ve mirasçılar terekenin borçlarından sorumlu olmaz.

## b034 · miras · zor
**Soru:** Bir kişinin bilgisayarda yazıp çıktısını imzaladığı vasiyetname geçerli midir? Geçersizse mirasçılar ne yapmalıdır?
**İlgili hüküm:** TMK m. 538: El yazılı vasiyetname, düzenleme yeri ve tarihi de içinde olmak üzere baştan sona mirasbırakanın el yazısıyla yazılmalı ve imzalanmalıdır. TMK m. 557: Kanunda öngörülen şekle uyulmadan yapılmış tasarruf iptal edilebilir.
**Şartlar:** İptal davası, davacının tasarrufu, iptal sebebini ve hak sahibi olduğunu öğrendiği tarihten başlayarak bir yıl ve her halde vasiyetnamenin açılmasından itibaren iyiniyetli davalılara karşı on yıl içinde açılmalıdır (TMK m. 559).
**Uygulama:** Bilgisayar çıktısı el yazısı değildir; resmi vasiyetname şekline de uyulmamıştır. Bu nedenle şekil eksikliği vardır ve tasarruf iptal edilebilir.
**Sonuç:** Vasiyetname şekil yönünden sakattır; yasal mirasçılar süresi içinde iptal davası açarak hükümsüz kılınmasını sağlamalıdır.

## b035 · miras · orta
**Soru:** Deprem sonrası enkaz altında kalan ve ölmek üzere olan bir kişi, yanındaki iki kurtarma görevlisine son isteklerini söylüyor. Bu sözlü vasiyet geçerli olur mu?
**İlgili hüküm:** TMK m. 539-541: Ölüm tehlikesi, ulaşımın kesilmesi gibi olağanüstü durumlar nedeniyle resmi veya el yazılı vasiyetname yapamayan kişi, son arzularını iki tanığa anlatarak sözlü vasiyet yapabilir.
**Şartlar:** Tanıklar beyanı hemen yazıya geçirip imzalamalı ve gecikmeksizin sulh veya asliye hukuk hakimine vermelidir; mirasbırakan sonradan olağan şekilde vasiyetname yapma imkânı bulur ve bunun üzerinden bir ay geçerse sözlü vasiyet hükümsüz kalır.
**Uygulama:** Enkaz altında ölüm tehlikesi olağanüstü bir durumdur ve iki tanık mevcuttur; tanıklar şekil kurallarına uyarsa vasiyet geçerli olur.
**Sonuç:** Tanıklar beyanı yazıya geçirip hakime verirse sözlü vasiyetname geçerlidir.

## b036 · miras · orta
**Soru:** Annesine yıllarca ağır şiddet uygulayan bir oğul annesinin mirasından tamamen yoksun bırakılabilir mi?
**İlgili hüküm:** TMK m. 510: Saklı paylı mirasçı, mirasbırakana veya yakınlarına karşı ağır bir suç işlemişse ya da aile hukukundan doğan yükümlülüklerini ağır biçimde yerine getirmemişse mirasbırakan ölüme bağlı tasarrufla onu mirasçılıktan çıkarabilir.
**Şartlar:** Çıkarma ölüme bağlı tasarrufla yapılmalı ve sebep tasarrufta belirtilmelidir; çıkarılan mirasçı itiraz ederse sebebin doğruluğunu çıkarılandan yararlananlar ispat eder.
**Uygulama:** Anneye uzun süreli ağır şiddet, mirasbırakana karşı ağır suç niteliğindedir; anne vasiyetnamede bu sebebi açıkça yazarak oğlunu mirasçılıktan çıkarabilir.
**Sonuç:** Evet; sebep gösterilerek ölüme bağlı tasarrufla mirasçılıktan çıkarılabilir ve saklı payını da kaybeder.

## b037 · miras · orta
**Soru:** Babalarından kalan evi satmak isteyen üç kardeşten biri satışa razı olmuyor. Diğer iki kardeş evi satabilir mi, ne yapabilirler?
**İlgili hüküm:** TMK m. 640: Birden çok mirasçı bulunması halinde, mirasın geçmesiyle paylaşmaya kadar mirasçılar arasında tereke üzerinde elbirliği mülkiyeti oluşur; mirasçılar terekeye ait hakları birlikte kullanır ve tasarruflarda oybirliği gerekir.
**Şartlar:** Elbirliği mülkiyetinde kararlar oybirliğiyle alınır; anlaşma sağlanamazsa her mirasçı paylaşmayı (ortaklığın giderilmesini) isteyebilir.
**Uygulama:** Bir kardeşin rızası olmadan ev satılamaz; diğerleri sulh hukuk mahkemesinde ortaklığın giderilmesi davası açabilir. Bu davadan önce arabulucuya başvurmak dava şartıdır.
**Sonuç:** İki kardeş evi tek başına satamaz; arabuluculuktan sonuç alınamazsa ortaklığın giderilmesi davasıyla evin aynen bölünmesini ya da satışını isteyebilirler.

## b038 · esya · orta
**Soru:** Bir kişi tarlasını noter dışında, aralarında yazdıkları bir kâğıtla satıyor ve parayı alıyor. Alıcı tarlanın maliki olur mu?
**İlgili hüküm:** TMK m. 705-706 ve TBK m. 237: Taşınmaz mülkiyetinin kazanılması tescille olur; taşınmaz mülkiyetinin devrini amaçlayan sözleşmelerin geçerli olması resmi şekilde yapılmalarına bağlıdır.
**Şartlar:** Satış tapu müdürlüğünde resmi senetle yapılmalı ve tescil edilmelidir; satış vaadi ise noterde düzenleme şeklinde yapılabilir.
**Uygulama:** Adi yazılı sözleşme resmi şekle uymadığı için geçersizdir ve tescil de yapılmamıştır; alıcı malik olmamıştır. Ödenen bedel sebepsiz zenginleşme hükümlerine göre geri istenebilir.
**Sonuç:** Alıcı malik olmaz; sözleşme şekil eksikliği nedeniyle geçersizdir ve ödediği parayı geri isteyebilir.

## b039 · esya · zor
**Soru:** Tapuda kayıtlı olmayan bir araziyi yirmi beş yıldır kimse itiraz etmeden ekip biçen bir kişi arazinin kendi adına tescilini isteyebilir mi?
**İlgili hüküm:** TMK m. 713: Tapu kütüğünde kayıtlı olmayan bir taşınmazı davasız ve aralıksız olarak yirmi yıl süreyle ve malik sıfatıyla zilyetliğinde bulunduran kişi, o taşınmazın mülkiyetinin kendi adına tescilini isteyebilir (olağanüstü zamanaşımı).
**Şartlar:** Taşınmaz tapuya kayıtlı olmamalı ve özel mülkiyete elverişli olmalı; zilyetlik yirmi yıl davasız, aralıksız ve malik sıfatıyla sürmelidir. Dava ilan edilir ve itirazlar dinlenir.
**Uygulama:** Kişi yirmi beş yıldır itirazsız ve malik gibi araziyi kullanıyor; arazi devlet hüküm ve tasarrufu altındaki yerlerden değilse şartlar gerçekleşmiştir.
**Sonuç:** Kadastro veya tescil davası yoluyla arazinin kendi adına tescilini isteyebilir.

## b040 · esya · orta
**Soru:** Bir kişi taksitle aldığı buzdolabının parasını tamamen ödeyene kadar satıcının malik kalacağını kararlaştırıyor. Bu kayıt geçerli olur mu?
**İlgili hüküm:** TMK m. 763-764: Taşınır mülkiyetinin devri için zilyetliğin devri gerekir. Devredilen taşınırın mülkiyetinin devredende kalacağına ilişkin sözleşme, ancak alıcının yerleşim yerindeki noterlikte resmi siciline kaydedilmesiyle geçerli olur.
**Şartlar:** Mülkiyeti saklı tutma sözleşmesinin noterde resmi sicile kaydı gerekir; tüketici işlemlerinde ayrıca özel düzenlemeler saklıdır.
**Uygulama:** Kayıt noterde sicile işlenmemişse, buzdolabı teslim edildiği anda alıcı malik olur ve satıcı yalnızca alacaklı kalır.
**Sonuç:** Mülkiyeti saklı tutma kaydı ancak alıcının yerleşim yerindeki notere tescil ettirilirse geçerlidir.

## b041 · esya · zor
**Soru:** Bir kişi bisikletini arkadaşına emanet bırakıyor, arkadaşı bisikleti başkasına satıyor. Bisikletin sahibi bisikleti alıcıdan geri alabilir mi? Bisiklet çalınmış olsaydı sonuç değişir miydi?
**İlgili hüküm:** TMK m. 988-989: Bir taşınırı malik sıfatıyla iyiniyetle edinen kişi, devreden kişi o taşınırı emanet olarak almış olsa bile korunur. Çalınan, kaybedilen veya rızası dışında elinden çıkan taşınırın maliki ise onu her iyiniyetli edinenden beş yıl içinde geri isteyebilir.
**Şartlar:** Alıcının iyiniyetli olması gerekir. Eşyanın malikin rızasıyla elinden çıkmış (emanet) ya da rızası dışında çıkmış (çalınma) olması sonucu belirler.
**Uygulama:** Emanet bırakılan bisiklet malikin rızasıyla elinden çıkmıştır; iyiniyetli alıcı mülkiyeti kazanır ve malik ancak arkadaşından tazminat isteyebilir. Bisiklet çalınmış olsaydı malik beş yıl içinde iyiniyetli alıcıdan da geri isteyebilirdi.
**Sonuç:** Emanet halinde geri alamaz, arkadaşından tazminat ister; hırsızlık halinde beş yıl içinde bisikleti alıcıdan geri isteyebilirdi.

## b042 · esya · zor
**Soru:** Komşusu, bir gece izinsiz olarak bir kişinin bahçesinin bir bölümünü kapsayacak şekilde çit çekiyor. Bahçe sahibi hangi yollara başvurabilir ve ne kadar süresi vardır?
**İlgili hüküm:** TMK m. 981-983: Zilyet, gasp veya saldırıyı kuvvet kullanarak defedebilir; zilyetliğine saldırılan kişi saldırgana karşı saldırının önlenmesi ve zararın giderilmesi için dava açabilir.
**Şartlar:** Kuvvet ancak saldırı sırasında ve gerektiği ölçüde kullanılabilir. Dava, saldırıyı ve saldırganı öğrenmeden itibaren iki ay, her halde saldırıdan itibaren bir yıl içinde sulh hukuk mahkemesinde açılır.
**Uygulama:** Çit önceden fark edilmeden çekildiği için anında savunma imkânı geçmiştir; bahçe sahibi saldırıyı öğrendiğinden itibaren iki ay içinde sulh hukuk mahkemesinde müdahalenin önlenmesi davası açmalıdır.
**Sonuç:** Öğrenmeden itibaren iki ay, her halde bir yıl içinde sulh hukuk mahkemesinde zilyetlik davası açarak çitin kaldırılmasını isteyebilir.

## b043 · esya · orta
**Soru:** Tapu kaydında malik olarak görünen kişiden bir daire satın alan kişi, sonradan satıcının aslında gerçek malik olmadığı ortaya çıkarsa korunur mu?
**İlgili hüküm:** TMK m. 1023: Tapu kütüğündeki kayda iyiniyetle dayanarak mülkiyet veya başka bir ayni hak edinen üçüncü kişinin bu edinimi korunur.
**Şartlar:** Alıcının tapu kaydına güvenmiş olması ve kaydın yolsuz olduğunu bilmemesi ya da bilmesi gerekmemesi gerekir; kötüniyetli edinen korunmaz.
**Uygulama:** Alıcı tapudaki kayda dayanmış ve kaydın yolsuz olduğunu bilmiyorsa iyiniyetlidir; gerçek malik daireyi ondan geri alamaz, ancak kaydın yolsuz oluşmasına neden olanlardan tazminat isteyebilir.
**Sonuç:** İyiniyetli alıcı mülkiyeti kazanır ve korunur; gerçek malik zararını sorumlulardan ister.

## b044 · esya · orta
**Soru:** Arazisinin genel yola hiçbir bağlantısı olmayan bir malik, komşusunun arazisinden geçmek için ne yapabilir?
**İlgili hüküm:** TMK m. 747: Taşınmazından genel yola çıkmak için yeterli geçidi bulunmayan malik, tam bedeli karşılığında komşularından kendisine geçit hakkı tanınmasını isteyebilir (zorunlu geçit).
**Şartlar:** Genel yola yeterli bir geçidin bulunmaması ve bu durumun malikin kendi kusurundan kaynaklanmaması gerekir; geçit, komşuya en az zarar verecek yerden kurulur.
**Uygulama:** Malik önce komşusuyla anlaşmaya çalışır; anlaşamazsa mahkemeden tam bedel karşılığında zorunlu geçit hakkı kurulmasını ister ve geçidin yeri ile bedel bilirkişi yardımıyla belirlenir.
**Sonuç:** Tam bedeli ödeyerek mahkemeden zorunlu geçit hakkı tanınmasını isteyebilir.

## b045 · esya · orta
**Soru:** Bir apartmanda ortak giderlere katılmayan kat maliki için diğer malikler ne yapabilir, giderler nasıl paylaştırılır?
**İlgili hüküm:** Kat Mülkiyeti Kanunu m. 20: Kat malikleri, aralarında başka türlü anlaşma yoksa, ortak giderlere arsa payları oranında katılmakla yükümlüdür.
**Şartlar:** Yönetim planında farklı bir paylaştırma öngörülmüş olabilir. Kat mülkiyetinden doğan uyuşmazlıklarda dava açmadan önce arabulucuya başvurmak dava şartıdır; davalara sulh hukuk mahkemesi bakar.
**Uygulama:** Yönetici, borcunu ödemeyen malikten arsa payı oranındaki payını ister; ödenmezse icra takibi yapılabilir ya da arabuluculuktan sonuç alınamazsa sulh hukuk mahkemesinde dava açılır.
**Sonuç:** Gider payı kural olarak arsa payına göre belirlenir; ödenmeyen pay icra veya arabuluculuk sonrası açılacak davayla tahsil edilir.

## b046 · esya · orta
**Soru:** Üst katta oturan komşunun sürekli gece yarısı yüksek sesli müzik çalması karşısında alt kat maliki ne yapabilir?
**İlgili hüküm:** TMK m. 737: Herkes taşınmazını kullanırken komşularını olumsuz etkileyecek taşkınlıklardan kaçınmak zorundadır; yerel âdete, taşınmazın durumuna ve niteliğine göre komşular arasında katlanılması gereken düzeyi aşan gürültü gibi etkiler yasaktır.
**Şartlar:** Etkinin olağan katlanma sınırını aşması gerekir. Malikin taşkın kullanmasından zarar gören kişi, zararın giderilmesini ve saldırının önlenmesini isteyebilir (TMK m. 730).
**Uygulama:** Gece yarısı sürekli yüksek sesli müzik olağan katlanma sınırını aşar; alt kat maliki önce yönetime başvurabilir, sonuç alamazsa taşkınlığın önlenmesi ve zarar varsa tazmini için dava açabilir.
**Sonuç:** Komşuluk hukukuna dayanarak gürültünün önlenmesini ve uğradığı zararın giderilmesini mahkemeden isteyebilir.

## b047 · borclar_genel · kolay
**Soru:** Bir daire sahibi ile kiracı kira sözleşmesini yalnızca sözlü yapmış. Sözleşme yazılı olmadığı için geçersiz midir?
**İlgili hüküm:** TBK m. 12: Sözleşmelerin geçerliliği, kanunda aksi öngörülmedikçe hiçbir şekle bağlı değildir.
**Şartlar:** Kanun kira sözleşmesi için geçerlilik şekli öngörmemiştir; şekil serbestliği ilkesi uygulanır. Ancak ispat kuralları ayrıca dikkate alınmalıdır.
**Uygulama:** Sözlü kira sözleşmesi geçerlidir; uyuşmazlık çıkarsa tarafların sözleşmenin varlığını ve içeriğini ispatlaması gerekir ve kira bedelinin ödendiğine dair banka kayıtları gibi belgeler önem kazanır.
**Sonuç:** Sözleşme geçerlidir; yazılı olmaması yalnızca ispat güçlüğü yaratır.

## b048 · borclar_genel · zor
**Soru:** Bir kişi arkadaşının banka kredisine kefil olmak için yalnızca "kefilim" yazıp imzalıyor; kefalet miktarı yazılmamış ve eşinin izni de alınmamış. Kefalet geçerli midir?
**İlgili hüküm:** TBK m. 583-584: Kefalet sözleşmesi yazılı şekilde yapılmadıkça ve kefilin sorumlu olacağı azami miktar ile kefalet tarihi belirtilmedikçe geçerli olmaz; müteselsil kefil olma iradesi kefilin kendi el yazısıyla belirtilmelidir. Evli kişi, kanundaki istisnalar dışında eşinin yazılı rızasıyla kefil olabilir.
**Şartlar:** Yazılı şekil, azami miktar, tarih ve eş rızası birlikte aranır; ticari işletme veya esnaf işletmesiyle ilgili bazı kefaletlerde eş rızası aranmaz.
**Uygulama:** Azami miktar ve tarih yazılmamış, ayrıca eşin yazılı rızası alınmamıştır; kanunun geçerlilik şartları gerçekleşmemiştir.
**Sonuç:** Kefalet geçersizdir; banka bu kişiye kefil sıfatıyla başvuramaz.

## b049 · borclar_genel · orta
**Soru:** Ağır borç sıkıntısı içindeki bir kişi, değeri 2 milyon TL olan dairesini acil para ihtiyacı nedeniyle 600 bin TL'ye satıyor. Sonradan sözleşmeyle bağlı olmaktan kurtulabilir mi?
**İlgili hüküm:** TBK m. 28: Edimler arasında açık oransızlık bulunan sözleşme, zarar görenin zor durumundan, düşüncesizliğinden veya deneyimsizliğinden yararlanılarak kurulmuşsa, zarar gören sözleşmeyle bağlı olmadığını bildirebilir ya da oransızlığın giderilmesini isteyebilir.
**Şartlar:** Açık oransızlık ve zor durumun bilerek sömürülmesi gerekir. Hak, zor durumun ortadan kalktığı ya da düşüncesizlik veya deneyimsizliğin öğrenildiği tarihten itibaren bir yıl, her halde sözleşmeden itibaren beş yıl içinde kullanılır.
**Uygulama:** Daire değerinin üçte birinin altında satılmış ve satıcı zor durumdadır; alıcı bu durumu biliyorsa aşırı yararlanma vardır.
**Sonuç:** Satıcı süresi içinde bildirimle sözleşmeyle bağlı olmadığını ileri sürüp daireyi geri isteyebilir ya da bedelin uyarlanmasını talep edebilir.

## b050 · borclar_genel · orta
**Soru:** Bir koleksiyoncu, satıcının da orijinal sandığı bir tabloyu yüksek fiyata alıyor; tablonun kopya olduğu bir yıl sonra anlaşılıyor. Sözleşmeyi iptal edebilir mi?
**İlgili hüküm:** TBK m. 30-31 ve 39: Sözleşme kurulurken esaslı yanılmaya düşen taraf sözleşmeyle bağlı değildir. Yanılan taraf, yanılmayı öğrendiği tarihten başlayarak bir yıl içinde sözleşmeyle bağlı olmadığını bildirmezse sözleşmeyi onaylamış sayılır.
**Şartlar:** Yanılmanın esaslı olması, yani dürüstlük kurallarına göre sözleşmenin zorunlu temeli sayılan bir nitelikte olması gerekir; bildirim süresi öğrenmeden itibaren bir yıldır.
**Uygulama:** Tablonun orijinal olması bu sözleşmenin temelini oluşturur; bu konudaki yanılma esaslıdır ve alıcı kopyayı öğrendiği andan itibaren bir yıl içinde iptal bildiriminde bulunabilir.
**Sonuç:** Kopya olduğunu öğrendiği tarihten itibaren bir yıl içinde sözleşmeyle bağlı olmadığını bildirerek bedelin iadesini isteyebilir.

## b051 · borclar_genel · zor
**Soru:** Bir kişi, aracı kurumun çalışanı olmayan bir tanıdığının yalan beyanlarıyla kandırılarak bir şirketle sözleşme yapıyor. Şirket bu aldatmadan haberdar değildi. Sözleşme iptal edilebilir mi?
**İlgili hüküm:** TBK m. 36: Taraflardan biri karşı tarafın aldatmasıyla sözleşme yapmışsa, yanılması esaslı olmasa bile sözleşmeyle bağlı değildir. Üçüncü bir kişinin aldatması sonucu sözleşme yapan taraf, karşı taraf aldatmayı sözleşmenin kurulması sırasında biliyor veya bilmesi gerekiyorduysa sözleşmeyle bağlı değildir.
**Şartlar:** Aldatma üçüncü kişiden geliyorsa karşı tarafın bilmesi veya bilmesi gerekmesi şarttır; iptal hakkı aldatmanın öğrenilmesinden itibaren bir yıl içinde kullanılır.
**Uygulama:** Aldatan kişi şirketin çalışanı değildir ve şirketin aldatmayı bildiği ya da bilmesi gerektiği gösterilemiyor; bu durumda aldatmaya dayanarak iptal mümkün değildir.
**Sonuç:** Şirket aldatmayı bilmiyor veya bilmesi gerekmiyorsa sözleşme ayakta kalır; aldatılan kişi zararını aldatan üçüncü kişiden haksız fiil hükümlerine göre isteyebilir.

## b052 · borclar_genel · orta
**Soru:** Tehdit altında bir senet imzalayan kişi, tehdidin etkisi geçtikten ne kadar süre sonrasına kadar sözleşmeyle bağlı olmadığını ileri sürebilir?
**İlgili hüküm:** TBK m. 37 ve 39: Taraflardan biri karşı tarafın veya üçüncü bir kişinin korkutmasıyla sözleşme yapmışsa sözleşmeyle bağlı değildir. Korkutulan taraf, korkutmanın etkisinin ortadan kalktığı tarihten başlayarak bir yıl içinde bağlı olmadığını bildirmezse sözleşmeyi onaylamış sayılır.
**Şartlar:** Korkutmanın, kişinin kendisinin veya yakınlarının kişilik değerlerine ya da malvarlığına yönelik ağır ve yakın bir tehlike oluşturması gerekir.
**Uygulama:** Kişi tehdit sona erdikten ve etkisi ortadan kalktıktan sonra bir yıl içinde karşı tarafa bildirimde bulunmalıdır; bu süre geçerse sözleşme onaylanmış sayılır.
**Sonuç:** Korkutmanın etkisinin ortadan kalktığı tarihten itibaren bir yıl içinde sözleşmeyle bağlı olmadığını bildirebilir.

## b053 · borclar_genel · zor
**Soru:** On yaşındaki bir çocuk bahçede oynarken topla komşunun camını kırıyor. Komşu zararını kimden isteyebilir?
**İlgili hüküm:** TMK m. 369: Ev başkanı, ev düzenini sağlama ve gerekli özeni göstermedikçe, ev halkından olan küçüklerin verdiği zarardan sorumludur. TBK m. 49 ve 65 ayrıca çocuğun kendi sorumluluğunu düzenler.
**Şartlar:** Ev başkanının sorumluluğu kusursuz sorumluluktur; ancak olağan ve durumun gerektirdiği özeni gösterdiğini ispat ederse sorumluluktan kurtulur.
**Uygulama:** Çocuğun velisi ev başkanıdır; komşu ondan zararın giderilmesini isteyebilir. Veli, çocuğun gözetiminde gerekli özeni gösterdiğini ispat ederse sorumlu olmaz; bu durumda çocuğun ayırt etme gücüne göre kendi sorumluluğu ya da hakkaniyet sorumluluğu gündeme gelir.
**Sonuç:** Komşu zararını öncelikle ev başkanı olan veliden ister; veli özen gösterdiğini ispatlarsa sorumluluktan kurtulur.

## b054 · borclar_genel · zor
**Soru:** Bir kişi üç yıl önce uğradığı yaralanmanın sorumlusunu o tarihte öğrenmişti; fiil aynı zamanda ceza zamanaşımı sekiz yıl olan bir suç. Tazminat davası açmak için geç kalmış mıdır?
**İlgili hüküm:** TBK m. 72: Tazminat istemi, zarar görenin zararı ve tazminat yükümlüsünü öğrendiği tarihten başlayarak iki yılın ve her halde fiilin işlendiği tarihten başlayarak on yılın geçmesiyle zamanaşımına uğrar; tazminat ceza kanunlarının daha uzun bir zamanaşımı öngördüğü cezayı gerektiren bir fiilden doğmuşsa o zamanaşımı uygulanır.
**Şartlar:** Uzamış ceza zamanaşımı için fiilin suç oluşturması yeterlidir; failin cezalandırılmış olması şart değildir.
**Uygulama:** İki yıllık süre dolmuştur; ancak fiil sekiz yıllık ceza zamanaşımına tabi bir suçtur ve olaydan bu yana yalnızca üç yıl geçmiştir.
**Sonuç:** Geç kalmamıştır; daha uzun olan sekiz yıllık ceza zamanaşımı uygulanır ve dava açılabilir.

## b055 · borclar_genel · orta
**Soru:** Bir marketin çalışanı rafları düzenlerken dikkatsizce bir kasayı devirip müşterinin ayağını kırıyor. Müşteri tazminatı kimden isteyebilir?
**İlgili hüküm:** TBK m. 66: Adam çalıştıran, çalışanın kendisine verilen işin yürütülmesi sırasında başkalarına verdiği zarardan sorumludur; zararın doğmasını önlemek için durumun gerektirdiği özeni gösterdiğini ispat ederse sorumlu olmaz.
**Şartlar:** Zarar işin görülmesi sırasında ve işle bağlantılı olarak verilmiş olmalıdır. Adam çalıştıran ödediği tazminat için, kusurlu çalışana rücu edebilir.
**Uygulama:** Kasanın devrilmesi çalışanın işini yaparken olmuştur; market işletmecisi çalışanın seçiminde, talimat verilmesinde ve denetiminde gereken özeni gösterdiğini ispat edemezse sorumludur.
**Sonuç:** Müşteri tazminatı market işletmecisinden isteyebilir; ayrıca kusurlu çalışana karşı da haksız fiil hükümlerine göre başvurabilir.

## b056 · borclar_genel · kolay
**Soru:** Bahçesinde bağlı olmayan köpeğin yoldan geçen birini ısırması halinde köpeğin sahibi sorumlu olur mu?
**İlgili hüküm:** TBK m. 67: Hayvanı bulunduran, hayvanın verdiği zarardan sorumludur; zararın doğmasını önlemek için durumun gerektirdiği özeni gösterdiğini ispat ederse sorumluluktan kurtulur.
**Şartlar:** Hayvan bulunduranın kusuru aranmaz; özen gösterdiğini ispat yükü kendisindedir.
**Uygulama:** Köpeğin bağlı olmaması ve bahçenin yola açık olması gereken özenin gösterilmediğini gösterir.
**Sonuç:** Köpeğin sahibi sorumludur; yaralanan kişinin tedavi giderlerini ve diğer zararlarını ödemek zorundadır.

## b057 · borclar_genel · orta
**Soru:** Eski bir binanın çatısından düşen kiremit, kaldırımda yürüyen birinin başına isabet ediyor. Bina sahibinin kusuru olmadığını söylemesi onu sorumluluktan kurtarır mı?
**İlgili hüküm:** TBK m. 69: Bir binanın veya diğer bir yapı eserinin maliki, yapımındaki bozukluktan veya bakımındaki eksiklikten doğan zararları gidermekle yükümlüdür.
**Şartlar:** Yapı malikinin sorumluluğu kusursuz sorumluluktur; zarar yapım bozukluğu veya bakım eksikliğinden doğmalıdır. Malik, zarardan sorumlu olan başka kişilere rücu edebilir.
**Uygulama:** Çatıdan kiremit düşmesi bakım eksikliğini gösterir; malikin kendi kusurunun olmaması sonucu değiştirmez.
**Sonuç:** Bina maliki sorumludur; kusursuz olduğunu söylemesi onu kurtarmaz, ancak bakımı üstlenen kişilere rücu edebilir.

## b058 · borclar_genel · orta
**Soru:** Bir iş yerinde düşen tabelanın altında kalarak ağır yaralanan bir kişi maddi zararının yanında üzüntüsü için de para isteyebilir mi? Yakınlarının da bu hakkı var mıdır?
**İlgili hüküm:** TBK m. 56: Hakim, bedensel bütünlüğün zedelenmesi halinde olayın özelliklerini göz önünde tutarak zarar görene uygun bir miktar paranın manevi tazminat olarak ödenmesine karar verebilir; ağır bedensel zarar veya ölüm halinde zarar görenin veya ölenin yakınlarına da manevi tazminat verilebilir.
**Şartlar:** Bedensel zararın varlığı ve sorumluluk şartlarının gerçekleşmesi gerekir; miktar hakimin takdirindedir.
**Uygulama:** Kişi ağır yaralandığı için kendisi manevi tazminat isteyebilir; zarar ağır olduğundan yakınları da manevi tazminat talep edebilir.
**Sonuç:** Zarar gören maddi zararıyla birlikte manevi tazminat isteyebilir; bedensel zarar ağır olduğu için yakınları da bu hakka sahiptir.

## b059 · borclar_genel · orta
**Soru:** Mobil bankacılıkta yanlış IBAN'a 50.000 TL gönderen kişi, parayı alan ve iade etmeyen kişiden nasıl geri isteyebilir?
**İlgili hüküm:** TBK m. 77 ve 82: Haklı bir sebep olmaksızın bir başkasının malvarlığından veya emeğinden zenginleşen, bu zenginleşmeyi geri vermekle yükümlüdür. Geri isteme hakkı, öğrenmeden itibaren iki yıl ve her halde zenginleşmeden itibaren on yıl içinde kullanılmalıdır.
**Şartlar:** Bir tarafın zenginleşmesi, diğerinin fakirleşmesi, aralarında bağlantı ve haklı bir sebebin yokluğu gerekir.
**Uygulama:** Para bir borç ya da hukuki ilişki olmaksızın yanlışlıkla gönderilmiştir; alıcı haklı bir sebep olmadan zenginleşmiştir.
**Sonuç:** Gönderen kişi, iki yıllık süre içinde sebepsiz zenginleşme davası veya icra takibiyle parayı geri isteyebilir.

## b060 · borclar_genel · orta
**Soru:** Kiracının dört yıl önce ödemediği bir aylık kira bedeli için kiraya veren hâlâ dava açabilir mi?
**İlgili hüküm:** TBK m. 147: Kira bedelleri ve diğer dönemsel edimler beş yıllık zamanaşımına tabidir. TBK m. 149: Zamanaşımı alacağın muaccel olmasıyla işlemeye başlar.
**Şartlar:** Her kira dönemi için zamanaşımı o dönemin bedelinin muaccel olduğu tarihten başlar; zamanaşımı kesilmişse yeniden işlemeye başlar.
**Uygulama:** Söz konusu kira dört yıl önce muaccel olmuştur; beş yıllık süre henüz dolmamıştır.
**Sonuç:** Evet; beş yıllık zamanaşımı dolmadığı için kiraya veren bu alacağı talep edebilir.

## b061 · borclar_genel · zor
**Soru:** Zamanaşımı dolmak üzere olan bir alacak için borçlu, alacaklıya yazdığı mesajda borcunu kabul edip bir kısmını ödüyor. Sonra açılan davada mahkeme zamanaşımını kendiliğinden dikkate alabilir mi?
**İlgili hüküm:** TBK m. 154 ve 156: Borçlunun borcu ikrar etmesi, özellikle faiz ödemesi veya kısmen ödemede bulunması zamanaşımını keser ve kesilmeyle yeni bir zamanaşımı süresi işlemeye başlar. TBK m. 161: Hakim zamanaşımını kendiliğinden dikkate alamaz.
**Şartlar:** Kesilme için borcun ikrarı yeterlidir. Zamanaşımı bir def'idir ve borçlu tarafından ileri sürülmelidir.
**Uygulama:** Borçlunun borcu kabul edip kısmen ödemesi zamanaşımını kesmiş ve süreyi yeniden başlatmıştır. Borçlu ayrıca davada zamanaşımı def'ini ileri sürmezse hakim bunu kendiliğinden dikkate alamaz.
**Sonuç:** Zamanaşımı kesildiği için alacak zamanaşımına uğramamıştır; ayrıca hakim zamanaşımını kendiliğinden gözetemez.

## b062 · borclar_genel · orta
**Soru:** Bir sözleşmede borcun 1 Mart'ta ödeneceği yazıyor ve borçlu ödemiyor. Alacaklının borçluyu temerrüde düşürmek için ihtar çekmesi gerekir mi?
**İlgili hüküm:** TBK m. 117: Muaccel bir borcun borçlusu, alacaklının ihtarıyla temerrüde düşer. Borcun ifa edileceği gün birlikte belirlenmişse, bu günün geçmesiyle borçlu ihtara gerek olmaksızın temerrüde düşer.
**Şartlar:** Borcun muaccel olması ve vade gününün açıkça belirlenmiş olması gerekir; temerrüt halinde para borçlarında temerrüt faizi işler.
**Uygulama:** Ödeme günü sözleşmede 1 Mart olarak kesin biçimde kararlaştırılmıştır; bu günün geçmesiyle borçlu kendiliğinden temerrüde düşer.
**Sonuç:** İhtara gerek yoktur; borçlu 1 Mart'ın geçmesiyle temerrüde düşer ve temerrüt faizi işlemeye başlar.

## b063 · borclar_genel · zor
**Soru:** Bir mobilyacı ısmarlanan dolabı kararlaştırılan tarihte teslim etmiyor. Müşterinin hangi seçimlik hakları vardır?
**İlgili hüküm:** TBK m. 123-125: Karşılıklı sözleşmede borçlu temerrüde düşerse alacaklı uygun bir süre verir; süre de sonuçsuz kalırsa ifa ile gecikme tazminatı, ifadan vazgeçip olumlu zarar ya da sözleşmeden dönüp olumsuz zarar arasında seçim yapabilir.
**Şartlar:** Ek sürenin sonuçsuz kalacağı açıksa ya da ifa alacaklı için yararsız hale gelmişse süre verilmeden seçimlik haklar kullanılabilir.
**Uygulama:** Müşteri mobilyacıya makul bir ek süre tanır. Süre de geçerse dolabı ve gecikme zararını isteyebilir, dolaptan vazgeçip başka yerden daha pahalıya almanın farkını isteyebilir ya da sözleşmeden dönüp ödediğini geri alabilir.
**Sonuç:** Ek süreden sonra müşteri ifa ve gecikme tazminatı, olumlu zarar ya da sözleşmeden dönme ile olumsuz zarar arasında seçim yapar.

## b064 · borclar_genel · orta
**Soru:** Kiralanan bir düğün salonu, düğünden bir gün önce yıldırım düşmesi sonucu tamamen yanıyor. Salon sahibi yine de ücret isteyebilir mi?
**İlgili hüküm:** TBK m. 136: Borcun ifası borçlunun sorumlu tutulamayacağı sebeplerle imkânsızlaşırsa borç sona erer. Karşılıklı sözleşmelerde imkânsızlık nedeniyle borçtan kurtulan borçlu karşı taraftan aldığını sebepsiz zenginleşme hükümlerine göre geri vermekle yükümlüdür ve henüz ifa edilmemiş karşı edimi isteyemez.
**Şartlar:** İmkânsızlık sonraki ve borçlunun kusuru olmadan ortaya çıkmış olmalıdır; borçlu durumu gecikmeksizin karşı tarafa bildirmeli ve zararın artmasını önlemelidir.
**Uygulama:** Yıldırım düşmesi salon sahibinin kusurundan kaynaklanmayan bir olaydır; edim imkânsız hale geldiği için salon sahibinin borcu sona ermiştir.
**Sonuç:** Salon sahibi ücret isteyemez ve önceden alınmış kaporayı iade etmek zorundadır.

## b065 · borclar_genel · zor
**Soru:** Döviz kurunun beklenmedik biçimde birkaç kat artması nedeniyle dövize endeksli kira sözleşmesini ödeyemez hale gelen kiracı ne isteyebilir?
**İlgili hüküm:** TBK m. 138: Sözleşme kurulurken öngörülemeyen olağanüstü bir durum, borçludan kaynaklanmayan bir sebeple ortaya çıkar ve edimler arasındaki dengeyi borçlu aleyhine dürüstlük kuralına aykırı ölçüde bozarsa borçlu sözleşmenin uyarlanmasını, bu mümkün değilse dönmeyi isteyebilir.
**Şartlar:** Borçlu borcunu henüz ifa etmemiş ya da ifanın aşırı güçleşmesinden doğan haklarını saklı tutarak ifa etmiş olmalıdır.
**Uygulama:** Kurun olağan dalgalanmanın çok ötesinde artması öngörülemeyen bir durum sayılabilir; kiracı ödemeleri ihtirazi kayıtla yapmışsa mahkemeden kira bedelinin uyarlanmasını isteyebilir.
**Sonuç:** Kiracı aşırı ifa güçlüğüne dayanarak sözleşmenin uyarlanmasını, bu mümkün değilse sözleşmeden dönmeyi talep edebilir.

## b066 · borclar_genel · zor
**Soru:** Bir sözleşmede gecikilen her gün için çok yüksek bir ceza öngörülmüş. Ceza fahiş görünüyorsa mahkeme indirebilir mi? Borçlu tacir olsaydı ne olurdu?
**İlgili hüküm:** TBK m. 182: Hakim aşırı gördüğü ceza koşulunu kendiliğinden indirir. TTK m. 22: Tacir sıfatını taşıyan borçlu, sözleşmede kararlaştırılan ceza koşulunun fahiş olduğu iddiasıyla indirilmesini isteyemez.
**Şartlar:** İndirim için cezanın, alacaklının ifadaki yararı ve borçlunun kusuru gibi ölçütlere göre aşırı olması gerekir; tacir yasağı yalnızca tacir sıfatını taşıyan borçlu için geçerlidir.
**Uygulama:** Borçlu tacir değilse hakim fahiş cezayı kendiliğinden hakkaniyete uygun bir düzeye indirebilir. Borçlu tacirse fahişlik iddiasıyla indirim isteyemez; ancak cezanın onu ekonomik olarak mahvedecek düzeyde olması gibi istisnai durumlar tartışılabilir.
**Sonuç:** Tacir olmayan borçlu için hakim fahiş cezayı indirir; tacir olan borçlu ise kural olarak indirim isteyemez.

## b067 · borclar_ozel · zor
**Soru:** Kiracı iki aylık kirayı ödemiyor. Kiraya veren kiracıyı çıkarmak için hangi yollara başvurabilir?
**İlgili hüküm:** TBK m. 315: Kirayı ödemeyen kiracıya yazılı süre verilir, konut ve çatılı işyerinde en az otuz gün; ödenmezse sözleşme feshedilebilir. TBK m. 352/2: Bir kira yılında iki haklı ihtara sebep olan kiracıya karşı tahliye davası açılabilir.
**Şartlar:** İki haklı ihtar yolunda dava, kira yılının bitiminden itibaren bir ay içinde açılır. Kira uyuşmazlıklarında dava öncesi arabuluculuk dava şartıdır; icra yoluyla tahliye de mümkündür.
**Uygulama:** Kiraya veren otuz günlük ödeme süreli ihtar gönderir, kira ödenmezse sözleşmeyi feshedip tahliye ister. Aynı kira yılında iki haklı ihtar yapılmışsa yıl sonunda tahliye davası da açabilir.
**Sonuç:** Otuz günlük süreli ihtarla temerrüt nedeniyle fesih ya da iki haklı ihtar nedeniyle tahliye yolu kullanılabilir.

## b068 · borclar_ozel · orta
**Soru:** Konut kirasında kiraya veren yeni kira yılında kirayı istediği oranda artırabilir mi?
**İlgili hüküm:** TBK m. 344: Yenilenen kira dönemlerinde uygulanacak kira bedeline ilişkin anlaşmalar, bir önceki kira yılında tüketici fiyat endeksindeki on iki aylık ortalamalara göre değişim oranını geçmemek koşuluyla geçerlidir. Beş yıldan sonra kira bedeli hakim tarafından hakkaniyete göre belirlenir.
**Şartlar:** Kira artışı sözleşmede kararlaştırılmış olsa bile kanuni üst sınırı aşamaz; geçici dönemler için çıkarılan özel sınırlamalar da dikkate alınır.
**Uygulama:** Kiraya veren artış oranını belirlerken bir önceki kira yılındaki tüketici fiyat endeksinin on iki aylık ortalama değişimini geçemez; daha yüksek bir artış talebi bu sınıra indirilir.
**Sonuç:** Hayır; kira artışı bir önceki kira yılındaki on iki aylık TÜFE ortalamasıyla sınırlıdır, beş yıl dolduktan sonra ise kira tespit davası açılabilir.

## b069 · borclar_ozel · zor
**Soru:** Yeni ev satın alan bir kişi, evde oturan kiracıyı kendi oturması için çıkarmak istiyor. Bunu ne zaman ve nasıl yapabilir?
**İlgili hüküm:** TBK m. 350-351: Kiraya veren kendisi, eşi, altsoyu, üstsoyu veya bakmakla yükümlü olduğu kişiler için konut gereksinimi varsa sözleşmeyi dava yoluyla sona erdirebilir. Kiralananı sonradan edinen, edinmeden itibaren bir ay içinde kiracıya yazılı bildirimde bulunarak altı ay sonra dava açabilir.
**Şartlar:** İhtiyaç gerçek, samimi ve sürekli olmalıdır. Bildirim yapılmazsa yeni malik sözleşme süresinin bitiminden itibaren bir ay içinde dava açar; davadan önce arabulucuya başvurulur.
**Uygulama:** Yeni malik tapu devrinden itibaren bir ay içinde kiracıya yazılı bildirim yapar; altı ay geçince ve arabuluculuk sonuçsuz kalınca sulh hukuk mahkemesinde tahliye davası açar.
**Sonuç:** Edinmeden itibaren bir ay içinde bildirim yapıp altı ay sonra ihtiyaç nedeniyle tahliye davası açabilir.

## b070 · borclar_ozel · orta
**Soru:** On üç yıldır aynı evde oturan kiracıyı kiraya veren hiçbir sebep göstermeden çıkarabilir mi?
**İlgili hüküm:** TBK m. 347: Konut ve çatılı işyeri kiralarında kiraya veren, sözleşme süresinin bitimine dayanarak sözleşmeyi sona erdiremez; ancak on yıllık uzama süresinden sonra, her uzama yılının bitiminden en az üç ay önce bildirimle sebep göstermeden sona erdirebilir.
**Şartlar:** On yıllık uzama süresi sözleşme süresinin bitiminden sonra başlar; bildirimin yazılı yapılması ve uzama yılının bitiminden en az üç ay önce kiracıya ulaşması gerekir.
**Uygulama:** Sözleşmenin ilk süresi ve on yıllık uzama süresi dolmuşsa kiraya veren, içinde bulunulan uzama yılının bitiminden en az üç ay önce bildirimde bulunarak sözleşmeyi sona erdirebilir.
**Sonuç:** On yıllık uzama süresi dolmuşsa evet; uzama yılının bitiminden en az üç ay önce yazılı bildirimle sebep göstermeden sözleşmeyi sona erdirebilir.

## b071 · borclar_ozel · orta
**Soru:** Kiracı, kira sözleşmesiyle aynı gün imzaladığı tarihsiz tahliye taahhüdüne dayanılarak çıkarılabilir mi?
**İlgili hüküm:** TBK m. 352/1: Kiracı, kiralananın tesliminden sonra kiralananı belli bir tarihte boşaltmayı yazılı olarak üstlendiği halde boşaltmamışsa kiraya veren, bu tarihten başlayarak bir ay içinde dava açarak ya da icra takibi yaparak sözleşmeyi sona erdirebilir.
**Şartlar:** Taahhüt yazılı olmalı, kiralananın tesliminden sonra verilmeli ve belirli bir boşaltma tarihi içermelidir; kiracı aleyhine olan bu yol sıkı yorumlanır.
**Uygulama:** Taahhüt sözleşmeyle aynı gün, yani teslimden önce ya da teslimle birlikte alınmışsa kiracının iradesinin serbest olmadığı kabul edilir; ayrıca tarih boş bırakılmıştır.
**Sonuç:** Bu taahhüde dayanılarak tahliye istenemez; geçerli olması için teslimden sonra verilmiş ve belirli bir tarih taşıyan yazılı bir taahhüt gerekir.

## b072 · borclar_ozel · kolay
**Soru:** Kiraya veren konut kirası için kiracıdan altı aylık kira tutarında depozito istiyor. Bu talep hukuka uygun mudur?
**İlgili hüküm:** TBK m. 342: Konut ve çatılı işyeri kiralarında kiracıya güvence verme borcu getirilmişse, bu güvence üç aylık kira bedelini aşamaz; para veya kıymetli evrak olarak verilen güvence vadeli bir tasarruf hesabına yatırılır.
**Şartlar:** Üç aylık sınır emredicidir; güvence kiracı ve kiraya verenin rızası olmadan çekilemez.
**Uygulama:** Altı aylık kira tutarındaki depozito kanuni sınırı aşmaktadır; aşan kısım için kiracı bağlı değildir.
**Sonuç:** Talep sınırı aşıyor; kiraya veren en fazla üç aylık kira bedeli kadar güvence isteyebilir.

## b073 · borclar_ozel · zor
**Soru:** Bir kişinin ikinci el satın aldığı arabanın motorunda, satıştan dört ay sonra satış öncesinden kalma gizli bir arıza ortaya çıkıyor. Alıcının hakları nelerdir ve ne yapması gerekir?
**İlgili hüküm:** TBK m. 223, 227 ve 231: Alıcı satılanı gözden geçirip ayıbı uygun sürede bildirmelidir; gizli ayıp ortaya çıkınca hemen bildirilir. Alıcı dönme, bedel indirimi, ücretsiz onarım veya ayıpsız benzeriyle değişim haklarından birini seçer; davalar teslimden itibaren iki yılda zamanaşımına uğrar.
**Şartlar:** Ayıp teslim anında var olmalı ve alıcı bunu bilmemelidir. Satıcı alıcıyı ağır kusuruyla aldatmışsa bu zamanaşımından yararlanamaz.
**Uygulama:** Motor arızası olağan gözden geçirmeyle anlaşılamayacak gizli bir ayıptır; alıcı arızayı öğrenir öğrenmez satıcıya bildirmelidir.
**Sonuç:** Derhal bildirimde bulunan alıcı sözleşmeden dönebilir ya da indirim, onarım veya değişim isteyebilir; dava hakkı teslimden itibaren iki yıldır.

## b074 · tuketici · orta
**Soru:** Bir mağazadan satın alınan çamaşır makinesi iki hafta sonra arızalanıyor. Tüketicinin satıcıya karşı hakları nelerdir ve uyuşmazlıkta nereye başvurabilir?
**İlgili hüküm:** 6502 sayılı Tüketicinin Korunması Hakkında Kanun m. 11: Malın ayıplı olduğunun anlaşılması durumunda tüketici sözleşmeden dönme, bedelden indirim, ücretsiz onarım veya ayıpsız misliyle değiştirme haklarından birini kullanabilir; satıcı bu tercihi yerine getirmekle yükümlüdür.
**Şartlar:** Ayıbın teslim anında var olduğu kabul edilir; ayıplı maldan sorumluluk için kanundaki iki yıllık zamanaşımı uygulanır. Uyuşmazlıkta parasal sınıra göre tüketici hakem heyetine veya tüketici mahkemesine başvurulur.
**Uygulama:** Makine kısa süre içinde arızalandığı için ayıplıdır; tüketici dilerse ücretsiz onarım, dilerse yenisiyle değişim veya bedel iadesini seçebilir.
**Sonuç:** Tüketici seçimlik haklarından birini kullanabilir; satıcı kaçınırsa parasal sınıra göre hakem heyetine veya tüketici mahkemesine başvurur.

## b075 · tuketici · kolay
**Soru:** İnternetten satın aldığı ayakkabıyı beğenmeyen tüketici, hiçbir gerekçe göstermeden iade edebilir mi?
**İlgili hüküm:** 6502 sayılı Kanun m. 48 ve ilgili yönetmelik: Mesafeli sözleşmelerde tüketici, on dört gün içinde herhangi bir gerekçe göstermeksizin ve cezai şart ödemeksizin sözleşmeden cayma hakkına sahiptir.
**Şartlar:** Süre mal satışında malın teslim alındığı günden başlar; kanunda sayılan bazı mallarda (örneğin kişiye özel üretilenler) cayma hakkı yoktur.
**Uygulama:** Ayakkabı kişiye özel üretilmiş bir mal değildir; tüketici on dört gün içinde satıcıya cayma bildiriminde bulunursa bedel iade edilmelidir.
**Sonuç:** Evet; teslimden itibaren on dört gün içinde gerekçe göstermeden cayabilir.

## b076 · borclar_ozel · orta
**Soru:** Banyo tadilatını üstlenen usta işe başlaması gereken tarihten bir ay geçmesine rağmen hâlâ başlamamış. Ev sahibi teslim tarihini beklemek zorunda mıdır?
**İlgili hüküm:** TBK m. 473: Yüklenici işe zamanında başlamaz, sözleşme hükümlerine aykırı olarak geciktirir veya iş sahibine yüklenemeyecek bir sebeple işi öngörülen sürede bitiremeyecek duruma düşerse iş sahibi teslim gününü beklemeksizin sözleşmeden dönebilir.
**Şartlar:** Gecikmenin yükleniciden kaynaklanması ve işin süresinde bitirilemeyeceğinin açıkça anlaşılması gerekir.
**Uygulama:** Usta işe hiç başlamamış ve bir ay gecikmiştir; işin sözleşmedeki sürede bitirilmesi artık beklenemez.
**Sonuç:** Ev sahibi teslim tarihini beklemeden sözleşmeden dönebilir ve ödediği avansın iadesini isteyebilir.

## b077 · borclar_ozel · kolay
**Soru:** Bir davada avukatına vekalet veren müvekkil, dava sürerken avukatla çalışmaktan vazgeçebilir mi?
**İlgili hüküm:** TBK m. 512: Vekalet veren, vekaleti her zaman tek taraflı olarak geri alabilir; vekil de her zaman vekaletten çekilebilir. Uygun olmayan zamanda sözleşmeyi sona erdiren taraf, diğer tarafın bundan doğan zararını gidermekle yükümlüdür.
**Şartlar:** Azil için bir sebep gösterilmesi gerekmez; avukatlık ücretine ilişkin özel kurallar saklıdır.
**Uygulama:** Müvekkil avukatını istediği zaman azledebilir; ancak azil haklı bir sebebe dayanmıyorsa avukatlık ücreti konusunda Avukatlık Kanunu'ndaki kurallara göre ödeme yükümlülüğü doğabilir.
**Sonuç:** Evet; müvekkil vekaleti her zaman geri alabilir, ancak haksız azilde ücret ve zarar yükümlülükleri doğabilir.

## b078 · borclar_ozel · orta
**Soru:** Bir kişi kredi sözleşmesinde "adi kefil" olarak imza atmış. Banka borçlu ödemeyince doğrudan kefile başvurabilir mi?
**İlgili hüküm:** TBK m. 585-586: Adi kefalette alacaklı, borçluya başvurmadan kefili takip edemez; ancak borçlunun iflas etmiş veya aleyhine yapılan takipte kusuru olmaksızın zarara uğramış olması gibi kanuni durumlarda kefile başvurulabilir. Müteselsil kefalette ise alacaklı, borçlu temerrüde düştüğünde ve ihtar sonuçsuz kaldığında doğrudan kefile başvurabilir.
**Şartlar:** Kefilin sıfatı (adi veya müteselsil) kefalet sözleşmesinde belirlenir; müteselsil kefalet iradesi kefilin el yazısıyla belirtilmelidir.
**Uygulama:** Kişi adi kefil olduğu için banka önce asıl borçluya başvurmalı ve onu takip etmelidir; kanundaki istisnalar yoksa doğrudan kefile gidemez.
**Sonuç:** Banka doğrudan adi kefile başvuramaz; önce borçluyu takip etmesi gerekir.

## b079 · ticaret · orta
**Soru:** Bir tacir, işletmesi için aldığı bir kamyonun bedelini ödemiyor. Bu borç adi iş mi yoksa ticari iş mi sayılır, bunun önemi nedir?
**İlgili hüküm:** TTK m. 3 ve 19: Bir ticari işletmeyi ilgilendiren bütün işlem ve fiiller ticari işlerdendir. Bir tacirin borçlarının ticari olması asıldır; gerçek kişi olan tacir işlemi yaparken bunun ticari işletmesiyle ilgili olmadığını karşı tarafa açıkça bildirmişse veya durum bunu gösteriyorsa borç adi sayılır.
**Şartlar:** Borçlunun tacir olması ve işin ticari işletmesiyle ilgili olması gerekir; aksini ispat yükü tacirdedir.
**Uygulama:** Kamyon işletme için alınmıştır; borç ticari iştir. Bu nitelik faiz, ceza koşulunun indirilememesi ve uyuşmazlığın asliye ticaret mahkemesinde görülmesi gibi sonuçlar doğurur.
**Sonuç:** Borç ticari iştir; uyuşmazlık ticari dava olarak asliye ticaret mahkemesinde görülür ve ticari işlere özgü kurallar uygulanır.

## b080 · ticaret · zor
**Soru:** İki şirket arasında ödenmeyen fatura bedeli için alacaklı şirket hemen dava açmak istiyor. Dava açmadan önce yapması gereken bir şey var mı ve hangi mahkemeye başvurmalıdır?
**İlgili hüküm:** TTK m. 4-5 ve 5/A: Her iki tarafın ticari işletmesiyle ilgili davalar ticari davadır ve asliye ticaret mahkemesinde görülür. Konusu bir miktar paranın ödenmesi olan ticari alacak ve tazminat davalarında dava açmadan önce arabulucuya başvurmak dava şartıdır.
**Şartlar:** Uyuşmazlık iki tarafın ticari işletmesiyle ilgili ve para alacağı olmalıdır; son tutanak dava dilekçesine eklenir.
**Uygulama:** Fatura alacağı iki şirketin ticari işletmesiyle ilgili bir para alacağıdır. Alacaklı önce arabulucuya başvurur; anlaşma olmazsa son tutanakla asliye ticaret mahkemesinde dava açar. Arabulucuya gidilmeden açılan dava usulden reddedilir.
**Sonuç:** Önce arabulucuya başvurmak zorundadır; anlaşma olmazsa asliye ticaret mahkemesinde dava açar. Alternatif olarak doğrudan icra takibi de yapılabilir.

## b081 · ticaret · orta
**Soru:** Asliye ticaret mahkemesinin bakması gereken bir dava yanlışlıkla asliye hukuk mahkemesinde açılırsa ne olur?
**İlgili hüküm:** TTK m. 5: Asliye ticaret mahkemesi ile asliye hukuk mahkemesi arasındaki ilişki görev ilişkisidir. HMK m. 1 ve 115: Görev kamu düzenindendir; mahkeme davanın her aşamasında görevli olup olmadığını kendiliğinden gözetir.
**Şartlar:** Görevsizlik kararı verildiğinde, kararın kesinleşmesinden itibaren iki hafta içinde görevli mahkemeye gönderilmesi talep edilmelidir (HMK m. 20).
**Uygulama:** Asliye hukuk mahkemesi davanın ticari dava olduğunu fark ettiğinde görevsizlik kararı verir; taraflardan biri süresinde başvurursa dosya asliye ticaret mahkemesine gönderilir.
**Sonuç:** Mahkeme görevsizlik kararı verir; iki hafta içinde başvurulursa dava görevli asliye ticaret mahkemesinde devam eder, başvurulmazsa açılmamış sayılır.

## b082 · ticaret · orta
**Soru:** Bir limited şirketin ortakları şirketin borçlarından kişisel malvarlıklarıyla sorumlu olur mu? Kollektif şirkette durum nasıldır?
**İlgili hüküm:** TTK m. 124: Ticaret şirketleri kollektif, komandit, anonim, limited ve kooperatif şirketlerdir. Anonim ve limited şirketlerde ortaklar kural olarak taahhüt ettikleri sermaye ile sorumludur; kollektif şirkette ortaklar, şirket malvarlığı yetmezse şirket borçlarından sınırsız ve müteselsilen sorumludur.
**Şartlar:** Sermaye şirketlerinde kamu alacakları gibi özel kanunlarda öngörülen sorumluluk halleri saklıdır; kollektif şirkette önce şirkete başvurulması gerekir.
**Uygulama:** Limited şirketin ticari borcu için alacaklı ortakların kişisel mallarına kural olarak gidemez; kollektif şirkette ise şirket malvarlığı yetmezse ortaklardan tahsil edebilir.
**Sonuç:** Limited şirket ortağı ticari borçlardan kural olarak sermaye taahhüdüyle sınırlı sorumludur; kollektif şirket ortağı ise sınırsız ve müteselsil sorumludur.

## b083 · ticaret · orta
**Soru:** Bir bono üzerinde vade tarihi yazılmamış. Senet geçerli midir, ne zaman ödenir?
**İlgili hüküm:** TTK m. 776-777: Bononun zorunlu unsurları arasında vade de sayılır; ancak vadesi gösterilmemiş bono görüldüğünde ödenecek bono sayılır.
**Şartlar:** Senette "bono" veya "emre yazılı senet" kaydı, kayıtsız şartsız belirli bir bedelin ödenmesi vaadi, lehtarın adı, düzenleme tarihi ve düzenleyenin imzası bulunmalıdır; bunlardan biri eksikse senet bono sayılmaz.
**Uygulama:** Vade eksikliği kanunda özel olarak çözümlenmiştir ve bonoyu geçersiz kılmaz; senet ibraz edildiğinde ödenmesi gereken bono olarak değerlendirilir.
**Sonuç:** Diğer zorunlu unsurlar tamsa senet geçerlidir ve görüldüğünde ödenir.

## b084 · ticaret · orta
**Soru:** Aynı şehirde düzenlenmiş ve ödenecek bir çeki hamili on beş gün sonra bankaya ibraz ediyor, karşılığı çıkmıyor. Hamil cirantalara başvurabilir mi?
**İlgili hüküm:** TTK m. 796: Düzenlendiği yerde ödenecek çek on gün içinde, düzenlendiği yerden başka bir yerde ödenecek çek ise aynı kıtada bulunuyorlarsa bir ay içinde ibraz edilmelidir. Süresinde ibraz edilip ödenmeyen çek için hamil cirantalara, düzenleyene ve diğer borçlulara başvurabilir.
**Şartlar:** Başvuru hakkının korunması için süresinde ibraz ve karşılıksızlığın kanuni şekilde tespit edilmesi gerekir.
**Uygulama:** Çek aynı yerde ödenecekti; ibraz süresi on gündü ve hamil on beşinci günde ibraz etmiştir. Süre geçtiği için cirantalara karşı başvuru hakkı kaybedilmiştir.
**Sonuç:** Hamil cirantalara başvuramaz; düzenleyene karşı ise sebepsiz zenginleşme gibi genel hükümlere dayanan hakları saklı kalır.

## b085 · ticaret · zor
**Soru:** Vadesi iki yıl önce dolmuş bir bonoyu elinde tutan hamil, bonoyu düzenleyen kişiye ve senedi ciro eden kişiye karşı hâlâ kambiyo senedine dayanarak başvurabilir mi?
**İlgili hüküm:** TTK m. 749 ve 778: Bono düzenleyenine karşı kambiyo senedinden doğan istemler vadeden itibaren üç yıl; hamilin cirantalara karşı istemleri ise süresinde yapılan protesto tarihinden veya protesto kaydı varsa vadeden itibaren bir yıl geçmekle zamanaşımına uğrar.
**Şartlar:** Kambiyo zamanaşımı dolmuşsa hamil, kambiyo senedine özgü takip yolunu kullanamaz; temel ilişkiye veya sebepsiz zenginleşmeye dayalı genel hakları ayrıca değerlendirilir.
**Uygulama:** Vadeden itibaren iki yıl geçmiştir; düzenleyene karşı üç yıllık süre dolmamıştır. Cirantaya karşı bir yıllık süre ise geçmiştir.
**Sonuç:** Düzenleyene karşı başvurabilir; cirantaya karşı kambiyo istemi zamanaşımına uğramıştır.

## b086 · ticaret · orta
**Soru:** Rakip bir firma, bir şirketin ürünlerine çok benzeyen ambalajla ürün satarak müşterilerde karışıklık yaratıyor. Şirket hangi davaları ne kadar süre içinde açabilir?
**İlgili hüküm:** TTK m. 54-60: Rakipler arasındaki ilişkileri etkileyen aldatıcı veya dürüstlük kuralına aykırı davranışlar haksız rekabettir. Haksız rekabetten zarar gören kişi, fiilin haksız olup olmadığının tespitini, haksız rekabetin men'ini, sonuçlarının ortadan kaldırılmasını ve kusur varsa tazminat isteyebilir.
**Şartlar:** Başkasının ürünleriyle karışıklık yaratan önlemler haksız rekabet örneğidir. Davalar öğrenmeden itibaren bir yıl, her halde doğumdan itibaren üç yıl içinde açılmalıdır.
**Uygulama:** Benzer ambalaj kullanımı müşteri karışıklığı yaratıyor; şirket tespit, men, ambalajların toplatılması ve zararın giderilmesi için dava açabilir.
**Sonuç:** Şirket öğrenmeden itibaren bir yıl, her halde üç yıl içinde haksız rekabetin tespiti, men'i, sonuçlarının ortadan kaldırılması ve tazminat davaları açabilir.

## b087 · ticaret · zor
**Soru:** İki tacir arasındaki alacak davasında davacı tacir, kendi ticari defterlerindeki kayıtları delil olarak gösteriyor. Bu kayıtlar onun lehine delil olabilir mi?
**İlgili hüküm:** HMK m. 222: Ticari defterler, kanuna uygun tutulmuş olması, açılış ve kapanış onaylarının yapılmış bulunması ve kayıtların birbirini doğrulaması şartıyla sahibi lehine delil olur; karşı taraf, aynı şekilde tutulmuş kendi defter kayıtlarıyla veya başka delillerle aksini ispat edebilir.
**Şartlar:** Uyuşmazlığın tacirler arasında ve ticari bir işten kaynaklanması, defterlerin usulüne uygun tutulması ve onaylarının bulunması gerekir.
**Uygulama:** Davacının defterleri usulüne uygun ve onaylıysa kayıtlar onun lehine delil olur; davalının defterleri aksi yönde kayıt içeriyorsa veya davalı başka delillerle aksini ispat ederse delil gücü ortadan kalkar.
**Sonuç:** Kanuni şartları taşıyan ticari defter kayıtları sahibi lehine delil olabilir; karşı tarafın aksini ispat hakkı saklıdır.

## b088 · devletler_ozel · zor
**Soru:** Milli hukukuna göre on dokuz yaşında ergin olan yabancı bir kişi, on sekiz yaşındayken Türkiye'de bir mal satın alıyor. Sözleşme ehliyetsizlik nedeniyle geçersiz sayılır mı?
**İlgili hüküm:** MÖHUK m. 9: Hak ve fiil ehliyeti kişinin milli hukukuna tabidir. Milli hukukuna göre ehliyetsiz olan kişi, işlem yaptığı ülke hukukuna göre ehil ise bu işlemle bağlıdır; aile ve miras hukukuna ilişkin işlemler ile başka ülkedeki taşınmazlara ilişkin ayni hak işlemleri bu kuralın dışındadır.
**Şartlar:** İşlemin, işlem yapılan ülke hukukuna göre ehil sayılan biri tarafından yapılması ve aile, miras veya yabancı ülkedeki taşınmaz işlemi olmaması gerekir.
**Uygulama:** Kişi milli hukukuna göre henüz ergin değildir; ancak Türk hukukuna göre on sekiz yaşında erginlik başladığından Türkiye'de yaptığı satış işlemi bakımından ehil sayılır.
**Sonuç:** Sözleşme geçerlidir; kişi Türk hukukuna göre ehil olduğu için işlemle bağlıdır.

## b089 · devletler_ozel · orta
**Soru:** Bir Türk şirketi ile bir Alman şirketi arasındaki satış sözleşmesinde hangi hukukun uygulanacağı yazılmamış. Uyuşmazlık Türk mahkemesinde görülürse hakim hangi hukuku uygular?
**İlgili hüküm:** MÖHUK m. 24: Sözleşmeden doğan borç ilişkileri tarafların açık olarak seçtikleri hukuka tabidir. Seçim yapılmamışsa sözleşme, onunla en sıkı ilişkili hukuka tabidir; bu hukuk kural olarak karakteristik edim borçlusunun sözleşmenin kuruluşu sırasındaki işyeri hukukudur.
**Şartlar:** Önce açık bir hukuk seçimi olup olmadığına bakılır; satış sözleşmesinde karakteristik edim malı teslim eden satıcının edimidir. Uluslararası sözleşmeler (örneğin uluslararası satımla ilgili antlaşmalar) öncelikle uygulanabilir.
**Uygulama:** Taraflar hukuk seçmemiştir; satıcı hangi şirketse onun işyerinin bulunduğu ülke hukuku, sözleşmeyle en sıkı ilişkili hukuk olarak uygulanır.
**Sonuç:** Hakim, karakteristik edim borçlusu olan satıcının işyeri hukukunu uygular; daha sıkı ilişkili bir hukuk varsa o hukuku esas alabilir.

## b090 · devletler_ozel · orta
**Soru:** Türk bir turist Yunanistan'da bir Türk vatandaşının kiraladığı tekneyle çarpışarak yaralanıyor. Tazminat davası Türkiye'de açılırsa hangi ülkenin hukuku uygulanır?
**İlgili hüküm:** MÖHUK m. 34: Haksız fiilden doğan borç ilişkileri fiilin işlendiği yer hukukuna tabidir; fiil ile zarar farklı ülkelerdeyse zararın meydana geldiği ülke hukuku uygulanır. Olayın başka bir ülkeyle daha sıkı ilişkisi varsa o ülkenin hukuku uygulanır.
**Şartlar:** Kural işlendiği yer hukukudur; daha sıkı ilişki istisnası, örneğin tarafların aynı ülkenin vatandaşı ve mutad meskeninin orada olması gibi bağlantılarla gündeme gelir.
**Uygulama:** Kaza Yunanistan'da olmuştur; ancak iki taraf da Türk vatandaşıdır ve mutad meskenleri Türkiye'dedir. Olayın Türkiye ile daha sıkı ilişkili olduğu kabul edilebilir.
**Sonuç:** Kural olarak Yunan hukuku uygulanır; ancak olayın Türkiye ile daha sıkı ilişkili olduğu kabul edilirse hakim Türk hukukunu uygulayabilir.

## b091 · devletler_ozel · orta
**Soru:** Alman vatandaşı bir kişi ölüyor ve geride Antalya'da bir villa bırakıyor. Villanın mirasına hangi ülkenin hukuku uygulanır?
**İlgili hüküm:** MÖHUK m. 20: Miras, ölenin milli hukukuna tabidir; Türkiye'de bulunan taşınmazlar hakkında Türk hukuku uygulanır.
**Şartlar:** Taşınır mallar bakımından ölenin milli hukuku, Türkiye'deki taşınmazlar bakımından Türk hukuku esas alınır; mirasın açılması, iktisabı ve paylaşımı da aynı kurallara tabidir.
**Uygulama:** Villa Türkiye'de bulunan bir taşınmazdır; mirasçıların kimler olduğu ve payları bu taşınmaz bakımından Türk Medeni Kanunu'na göre belirlenir.
**Sonuç:** Antalya'daki villanın mirasına Türk hukuku uygulanır; ölenin diğer malları ise Alman hukukuna tabidir.

## b092 · devletler_ozel · zor
**Soru:** Bir Fransız mahkemesinin verdiği ve bir Türk şirketini ödemeye mahkûm eden kararın Türkiye'de icra edilebilmesi için ne gerekir?
**İlgili hüküm:** MÖHUK m. 50-54: Yabancı mahkemelerin hukuk davalarında verdiği kesinleşmiş kararlar, Türk mahkemesinden tenfiz kararı alınarak icra edilir. Bunun için karşılıklılık bulunmalı, konu Türk mahkemelerinin münhasır yetkisinde olmamalı, karar kamu düzenine açıkça aykırı olmamalı ve savunma hakkına uyulmuş olmalıdır.
**Şartlar:** Tenfiz davasına asliye hukuk mahkemesi bakar; yetkili mahkeme karşı tarafın Türkiye'deki yerleşim yeri, yoksa sakin olduğu yer, o da yoksa Ankara, İstanbul veya İzmir mahkemesidir.
**Uygulama:** Alacaklı, Türk şirketinin merkezinin bulunduğu yer asliye hukuk mahkemesinde tenfiz davası açar; şartlar varsa karar Türk ilamı gibi icra edilir.
**Sonuç:** Şirketin yerleşim yeri asliye hukuk mahkemesinden tenfiz kararı alınmalıdır; karşılıklılık, kamu düzeni ve savunma hakkı şartları aranır.

## b093 · devletler_ozel · orta
**Soru:** Bir Türk mahkemesinin uygulaması gereken yabancı hukuk kuralı, Türk hukukunun temel değerleriyle açıkça çelişiyorsa hakim ne yapar?
**İlgili hüküm:** MÖHUK m. 5: Yetkili yabancı hukukun belirli bir olaya uygulanan hükmü Türk kamu düzenine açıkça aykırı olduğu takdirde, bu hüküm uygulanmaz; gerekli görülen hallerde Türk hukuku uygulanır.
**Şartlar:** Aykırılık yabancı hukukun soyut içeriğine göre değil, somut olaya uygulanmasının doğuracağı sonuca göre değerlendirilir ve açık olmalıdır.
**Uygulama:** Hakim önce yabancı hukuku uygular; uygulama sonucunda örneğin cinsiyete dayalı ağır bir eşitsizlik gibi açık bir kamu düzeni ihlali doğuyorsa yalnızca o hükmü uygulamaz ve boşluğu gerekiyorsa Türk hukukuyla doldurur.
**Sonuç:** Kamu düzenine açıkça aykırı olan yabancı hukuk hükmü uygulanmaz; gerekirse yerine Türk hukuku uygulanır.

## b094 · devletler_ozel · orta
**Soru:** Bir Türk vatandaşıyla iki yıldır evli olan yabancı bir kişi, evlilik yoluyla Türk vatandaşlığı için başvurabilir mi?
**İlgili hüküm:** 5901 sayılı Türk Vatandaşlığı Kanunu m. 16: Bir Türk vatandaşı ile en az üç yıldan beri evli olan ve evliliği devam eden yabancılar Türk vatandaşlığını kazanmak için başvurabilir.
**Şartlar:** Aile birliği içinde yaşamak, evlilik birliğinin gereklerine aykırı faaliyette bulunmamak ve milli güvenlik ile kamu düzeni bakımından engel teşkil edecek bir hali bulunmamak gerekir; evlenme tek başına vatandaşlık kazandırmaz.
**Uygulama:** Evlilik henüz iki yıldır; üç yıllık asgari süre dolmamıştır.
**Sonuç:** Şu an başvuramaz; evliliğin üçüncü yılı dolduktan sonra diğer şartlar da varsa başvurabilir.

## b095 · usul_gorev_yetki · kolay
**Soru:** İzmir'de oturan bir kişiye Ankara'da oturan alacaklı bir alacak davası açacak. Kanunda özel bir kural yoksa dava nerede açılır?
**İlgili hüküm:** HMK m. 6: Genel yetkili mahkeme, davalı gerçek veya tüzel kişinin davanın açıldığı tarihteki yerleşim yeri mahkemesidir.
**Şartlar:** Kanunda özel veya kesin yetki kuralı bulunmamalıdır; özel yetki kuralı varsa davacı genel ile özel yetkili mahkeme arasında seçim yapabilir.
**Uygulama:** Davalının yerleşim yeri İzmir'dir; özel bir yetki kuralı yoksa genel yetki kuralı uygulanır.
**Sonuç:** Dava, davalının yerleşim yeri olan İzmir'de açılır.

## b096 · usul_gorev_yetki · zor
**Soru:** İstanbul'da oturan bir yazılımcı, Konya'da oturan müşterisinden sözleşmeye dayalı ücret alacağını tahsil etmek için kendi şehrinde dava açabilir mi?
**İlgili hüküm:** HMK m. 10: Sözleşmeden doğan davalar, sözleşmenin ifa edileceği yer mahkemesinde de açılabilir. TBK m. 89: Aksi kararlaştırılmadıkça para borçları alacaklının ödeme zamanındaki yerleşim yerinde ödenir.
**Şartlar:** Sözleşmede ifa yeri veya yetki konusunda geçerli farklı bir kararlaştırma bulunmamalıdır.
**Uygulama:** Ücret alacağı bir para borcudur ve kural olarak alacaklının yerleşim yeri olan İstanbul'da ödenir; İstanbul bu nedenle ifa yeridir ve davacı genel yetkili Konya ile özel yetkili İstanbul arasında seçim yapabilir.
**Sonuç:** Evet; para borcunun ifa yeri İstanbul olduğundan dava İstanbul'da da açılabilir.

## b097 · usul_gorev_yetki · orta
**Soru:** Bursa'da oturan bir sürücü, Eskişehir'de bir alışveriş merkezinin otoparkında Ankara'da oturan bir kişinin aracına çarpıyor. Zarar gören hangi şehirlerde dava açabilir?
**İlgili hüküm:** HMK m. 16: Haksız fiilden doğan davalarda, haksız fiilin işlendiği veya zararın meydana geldiği ya da gelme ihtimalinin bulunduğu yer yahut zarar görenin yerleşim yeri mahkemesi de yetkilidir. HMK m. 6: Genel yetkili mahkeme davalının yerleşim yeridir.
**Şartlar:** Bu yetki kuralları kesin değildir; davacı seçimlik hakkını kullanır.
**Uygulama:** Davalının yerleşim yeri Bursa, fiilin işlendiği ve zararın doğduğu yer Eskişehir, zarar görenin yerleşim yeri Ankara'dır.
**Sonuç:** Zarar gören Bursa, Eskişehir veya Ankara mahkemelerinden birinde dava açabilir.

## b098 · usul_gorev_yetki · orta
**Soru:** Antalya'daki bir arsanın mülkiyetine ilişkin davada taraflar, sözleşmeyle davanın İstanbul'da görülmesini kararlaştırmış. Bu yetki sözleşmesi geçerli midir?
**İlgili hüküm:** HMK m. 12: Taşınmaz üzerindeki ayni hakka ilişkin davalarda taşınmazın bulunduğu yer mahkemesi kesin yetkilidir. Kesin yetkinin bulunduğu hallerde taraflar yetki sözleşmesi yapamaz (HMK m. 17).
**Şartlar:** Kesin yetki kamu düzenine ilişkindir; mahkeme bunu kendiliğinden gözetir ve taraflar başka bir mahkemeyi yetkilendiremez.
**Uygulama:** Arsa mülkiyeti ayni hakka ilişkindir ve arsa Antalya'dadır; İstanbul'u yetkili kılan sözleşme kesin yetki kuralına aykırıdır.
**Sonuç:** Yetki sözleşmesi geçersizdir; dava yalnızca Antalya'daki mahkemede açılabilir.

## b099 · usul_gorev_yetki · orta
**Soru:** Bir elektronik mağazası ile tüketici arasındaki sözleşmeye "doğacak uyuşmazlıklarda İstanbul mahkemeleri yetkilidir" maddesi konmuş. Bu madde tüketiciyi bağlar mı?
**İlgili hüküm:** HMK m. 17-18: Tacirler veya kamu tüzel kişileri, aralarında doğmuş veya doğabilecek bir uyuşmazlık hakkında bir veya birden fazla mahkemeyi yetki sözleşmesiyle yetkilendirebilir; yetki sözleşmesi yazılı olmalıdır.
**Şartlar:** Yetki sözleşmesi ancak her iki tarafın da tacir veya kamu tüzel kişisi olması halinde geçerlidir; tüketici tacir değildir ve tüketici işlemlerinde özel yetki kuralları uygulanır.
**Uygulama:** Taraflardan biri tüketici olduğu için yetki sözleşmesi yapma şartları gerçekleşmemiştir; madde geçersizdir ve tüketici kendi yerleşim yerindeki tüketici mahkemesinde de dava açabilir.
**Sonuç:** Madde tüketiciyi bağlamaz; yetki sözleşmesi yalnızca tacirler ve kamu tüzel kişileri arasında geçerlidir.

## b100 · usul_gorev_yetki · orta
**Soru:** Kesin yetki kuralı bulunmayan bir davada davalı, mahkemenin yetkisiz olduğunu ilk kez ikinci duruşmada ileri sürüyor. Mahkeme bu itirazı dikkate alır mı?
**İlgili hüküm:** HMK m. 19: Kesin yetkinin söz konusu olmadığı davalarda yetki itirazı, cevap dilekçesinde ileri sürülmelidir; yetki itirazında bulunan taraf, yetkili mahkemeyi de bildirmek zorundadır. Kesin yetki hallerinde ise mahkeme yetkisini kendiliğinden inceler.
**Şartlar:** Yetki itirazı ilk itirazdır; süresinde ve usulüne uygun yapılmazsa dinlenmez.
**Uygulama:** Kesin yetki olmadığı halde davalı itirazını cevap dilekçesinde değil, ikinci duruşmada yapmıştır; itiraz süresinde değildir.
**Sonuç:** Mahkeme bu yetki itirazını dikkate almaz ve davaya devam eder.

## b101 · usul_gorev_yetki · zor
**Soru:** Görevsizlik kararı verilen bir davada taraflar karar kesinleştikten sonra üç hafta boyunca hiçbir başvuruda bulunmuyor. Davanın akıbeti ne olur?
**İlgili hüküm:** HMK m. 20: Görevsizlik veya yetkisizlik kararı verilmesi halinde, taraflardan biri kararın kesinleşmesinden itibaren iki hafta içinde dilekçeyle başvurarak dava dosyasının görevli veya yetkili mahkemeye gönderilmesini talep etmezse dava açılmamış sayılır.
**Şartlar:** İki haftalık süre kesindir ve kesinleşmeden itibaren işler; başvuru kararı veren mahkemeye yapılır.
**Uygulama:** Kesinleşmeden itibaren üç hafta geçmiş ve hiçbir taraf dosyanın gönderilmesini istememiştir; iki haftalık süre kaçırılmıştır.
**Sonuç:** Dava açılmamış sayılır; davacı isterse aynı talepli yeni bir davayı görevli mahkemede açabilir.

## b102 · usul_gorev_yetki · orta
**Soru:** Bir tüketici, banka kredisi nedeniyle bankaya karşı dava açacak. Görevli mahkeme hangisidir, bulunduğu yerde bu mahkeme yoksa ne olur?
**İlgili hüküm:** 6502 sayılı Kanun m. 73: Tüketici işlemleri ile tüketiciye yönelik uygulamalardan doğabilecek uyuşmazlıklara ilişkin davalarda tüketici mahkemeleri görevlidir.
**Şartlar:** İşlemin tüketici işlemi olması, yani taraflardan birinin ticari veya mesleki olmayan amaçlarla hareket eden tüketici olması gerekir; tüketici mahkemesi kurulmamış yerlerde asliye hukuk mahkemesi tüketici mahkemesi sıfatıyla bakar.
**Uygulama:** Kişisel ihtiyaç için kullanılan banka kredisi tüketici işlemidir; uyuşmazlık tüketici mahkemesinde görülür.
**Sonuç:** Görevli mahkeme tüketici mahkemesidir; kurulmamışsa asliye hukuk mahkemesi tüketici mahkemesi sıfatıyla davaya bakar.

## b103 · arabuluculuk · zor
**Soru:** İşvereni tarafından iş sözleşmesi geçerli bir sebep gösterilmeden feshedilen bir işçi işe iade talep etmek istiyor. Hangi sürelere uyması ve hangi aşamalardan geçmesi gerekir?
**İlgili hüküm:** 4857 sayılı İş Kanunu m. 20 ve 7036 sayılı İş Mahkemeleri Kanunu m. 3: İşçi, fesih bildiriminin tebliğinden itibaren bir ay içinde işe iade talebiyle arabulucuya başvurmalıdır; anlaşma olmazsa son tutanaktan itibaren iki hafta içinde iş mahkemesinde dava açılır.
**Şartlar:** İş güvencesi hükümlerinin uygulanması için işyerinde otuz veya daha fazla işçi çalışması, işçinin en az altı aylık kıdeminin bulunması ve belirsiz süreli iş sözleşmesiyle çalışması gibi şartlar aranır.
**Uygulama:** İşçi bir ay içinde arabulucuya, anlaşma olmazsa iki hafta içinde iş mahkemesine başvurur. Arabulucuya gitmeden açılan dava usulden reddedilir.
**Sonuç:** Önce bir ay içinde arabulucuya, anlaşma olmazsa iki hafta içinde iş mahkemesine başvurmalıdır.

## b104 · arabuluculuk · zor
**Soru:** Arabuluculuk görüşmesinde taraflar anlaşıyor ve anlaşma belgesi imzalanıyor. Taraflardan biri anlaşmaya uymazsa diğeri bu belgeyle doğrudan icra takibi yapabilir mi?
**İlgili hüküm:** 6325 sayılı Hukuk Uyuşmazlıklarında Arabuluculuk Kanunu m. 18: Anlaşma belgesi taraflar, avukatları ve arabulucu tarafından birlikte imzalanırsa icra edilebilirlik şerhi aranmaksızın ilam niteliğinde belge sayılır; aksi halde taraflar mahkemeden icra edilebilirlik şerhi isteyebilir.
**Şartlar:** Anlaşmanın içeriğinin arabuluculuğa ve cebri icraya elverişli olması gerekir; şerh talebi çekişmesiz yargı işidir.
**Uygulama:** Belge yalnızca taraflar ve arabulucu tarafından imzalanmışsa, alacaklı önce görevli mahkemeden icra edilebilirlik şerhi almalıdır. Tarafların avukatları da imzalamışsa belge doğrudan ilam niteliğindedir.
**Sonuç:** Avukatlar da imzalamışsa doğrudan ilamlı icra takibi yapılabilir; aksi halde önce mahkemeden icra edilebilirlik şerhi alınmalıdır.

## b105 · usul_yargilama · orta
**Soru:** Bir dava dilekçesinde davacının imzası ve davalının adresi eksik. Mahkeme davayı hemen reddeder mi?
**İlgili hüküm:** HMK m. 119/2: Dava dilekçesinde kanunda sayılan bazı unsurların eksik olması halinde hakim, davacıya eksikliği tamamlaması için bir haftalık kesin süre verir; bu süre içinde eksiklik tamamlanmazsa dava açılmamış sayılır.
**Şartlar:** Bir haftalık kesin süre, tarafların adı ve adresi, imza ve talep sonucu gibi unsurlardaki eksiklikler için verilir; iddiaların dayanağı olan vakıalar, deliller ve hukuki sebepler gibi unsurlar bu süreye tabi değildir.
**Uygulama:** İmza ve davalının adresi kesin süre verilecek eksikliklerdendir; mahkeme davacıya bir hafta verir. Davacı bu süre içinde imzalayıp adresi bildirirse dava devam eder.
**Sonuç:** Mahkeme hemen reddetmez; bir haftalık kesin süre verir, eksiklik tamamlanmazsa dava açılmamış sayılır.

## b106 · usul_yargilama · orta
**Soru:** Kendisine dava dilekçesi tebliğ edilen davalı, belgelerini toplamak için daha fazla zamana ihtiyaç duyuyor. Cevap süresi nedir ve uzatılabilir mi? Hiç cevap vermezse ne olur?
**İlgili hüküm:** HMK m. 127-128: Cevap dilekçesi verme süresi dava dilekçesinin davalıya tebliğinden itibaren iki haftadır; cevap dilekçesinin hazırlanması önemli zorluklar içeriyorsa davalı süre içinde başvurarak ek süre isteyebilir ve bu süre bir ayı geçemez. Süresinde cevap vermeyen davalı, davacının ileri sürdüğü bütün vakıaları inkâr etmiş sayılır.
**Şartlar:** Ek süre talebi iki haftalık süre dolmadan yapılmalı ve haklı bir sebebe dayanmalıdır.
**Uygulama:** Davalı iki hafta içinde mahkemeye başvurarak belge toplamanın zorluğunu gösterir ve ek süre ister; mahkeme en fazla bir ay ek süre verebilir. Hiç cevap vermezse iddiaları inkâr etmiş sayılır, ancak sonradan savunmasını genişletemez.
**Sonuç:** Cevap süresi tebliğden itibaren iki haftadır, en fazla bir ay ek süre alınabilir; cevap vermeyen davalı bütün vakıaları inkâr etmiş sayılır.

## b107 · usul_yargilama · zor
**Soru:** Bir davada davacı, ön inceleme aşaması bittikten sonra davasını yeni bir vakıaya dayandırmak ve talebini artırmak istiyor. Bunu nasıl yapabilir?
**İlgili hüküm:** HMK m. 141 ve 176-177: Ön inceleme aşamasından sonra iddia ancak karşı tarafın açık muvafakatiyle ya da ıslahla genişletilebilir veya değiştirilebilir. Islah tahkikatın sonuna kadar ve aynı davada bir kez yapılabilir.
**Şartlar:** Karşı tarafın açık muvafakati yoksa ıslah gerekir; ıslah eden taraf, ıslahla geçersiz hale gelen işlemler nedeniyle oluşan yargılama giderlerini ve karşı tarafın zararını öder.
**Uygulama:** Ön inceleme bittiği için davacı ya davalının açık muvafakatini alır ya da tahkikat bitmeden ıslah dilekçesi vererek davasını yeni vakıaya dayandırıp talebini artırır. Daha önce ıslah yapılmışsa ikincisi mümkün değildir.
**Sonuç:** Karşı taraf açıkça kabul etmezse davacı, tahkikat bitmeden ve bir kez olmak üzere ıslah yoluyla iddiasını genişletebilir.

## b108 · usul_yargilama · zor
**Soru:** İş kazasında yaralanan bir kişi, tazminat miktarını bilirkişi raporu olmadan tam olarak belirleyemiyor. Hangi dava türünü seçmesi uygun olur?
**İlgili hüküm:** HMK m. 107: Davanın açıldığı tarihte alacağın miktarı veya değeri tam ve kesin olarak belirlenemiyorsa, alacaklı hukuki ilişkiyi ve asgari bir miktar veya değeri belirterek belirsiz alacak davası açabilir. HMK m. 109: Talep konusunun miktarı taraflar arasında tartışmasız veya açıkça belirli ise kısmi dava açılamaz.
**Şartlar:** Belirsiz alacak davası için miktarın dava açarken tam ve kesin olarak belirlenememesi gerekir; alacak sonradan tahkikatla belirlendiğinde davacı talebini artırabilir.
**Uygulama:** Tazminat miktarı ancak iş göremezlik oranı ve bilirkişi hesabıyla belirlenebilecektir; kişi asgari bir miktar göstererek belirsiz alacak davası açabilir ve bilirkişi raporundan sonra talebini artırır.
**Sonuç:** Belirsiz alacak davası açması uygundur; böylece rapordan sonra talebini ıslaha gerek kalmadan artırabilir.

## b109 · usul_yargilama · orta
**Soru:** Kira alacağı davasında davalı kiracı, kiraya verenin kendisine ödemesi gereken tamir masrafları için ayrıca alacaklı olduğunu söylüyor. Bu alacağı aynı davada nasıl ileri sürebilir?
**İlgili hüküm:** HMK m. 132-133: Davalı cevap dilekçesiyle birlikte, asıl dava ile karşı dava arasında bağlantı bulunması veya karşı davanın asıl davadaki alacakla takas ya da mahsup edilebilir bir alacağa ilişkin olması halinde karşı dava açabilir.
**Şartlar:** Karşı dava cevap dilekçesiyle açılmalıdır; asıl dava ile bağlantı veya takas-mahsup ilişkisi aranır ve karşı davanın ayrı bir harca tabi olduğu unutulmamalıdır.
**Uygulama:** Tamir masrafı alacağı aynı kira ilişkisinden doğmuştur ve kira alacağıyla takas edilebilir; kiracı cevap dilekçesiyle karşı dava açabilir ya da takas def'i ileri sürebilir.
**Sonuç:** Kiracı alacağını cevap dilekçesiyle birlikte karşı dava açarak veya takas def'iyle aynı davada ileri sürebilir.

## b110 · usul_yargilama · orta
**Soru:** Davacı da davalı da duruşmaya gelmediği için dosya işlemden kaldırılıyor. Davacı ne kadar sürede ne yapmazsa dava sona erer?
**İlgili hüküm:** HMK m. 150: Usulüne uygun olarak davetiye tebliğ edildiği halde taraflar duruşmaya gelmezse veya gelip de davayı takip etmezlerse dosya işlemden kaldırılır; dosya üç ay içinde yenilenmezse dava açılmamış sayılır. Yenilenen dava tekrar takipsiz bırakılırsa bir daha yenilenemez.
**Şartlar:** Yenileme dilekçeyle ve gerekli harç ödenerek yapılır; üç aylık süre işlemden kaldırma tarihinden itibaren işler.
**Uygulama:** Davacı üç ay içinde yenileme dilekçesi vermelidir; vermezse dava açılmamış sayılır. Dosya bir kez yenilendikten sonra tekrar takipsiz kalırsa ikinci kez yenilenemez.
**Sonuç:** İşlemden kaldırma tarihinden itibaren üç ay içinde yenilenmezse dava açılmamış sayılır.

## b111 · usul_yargilama · orta
**Soru:** Aynı alacak için aynı taraflar arasında birinci dava hâlâ görülürken davacı başka bir şehirde aynı davayı ikinci kez açıyor. İkinci davada mahkeme ne yapar?
**İlgili hüküm:** HMK m. 114 ve 115: Aynı davanın daha önceden açılmış ve hâlen görülmekte olmaması (derdestlik) dava şartıdır. Mahkeme dava şartlarını davanın her aşamasında kendiliğinden araştırır; dava şartı eksikliğini tespit ederse davayı usulden reddeder.
**Şartlar:** Derdestlik için tarafların, dava konusunun ve dava sebebinin aynı olması ve ilk davanın hâlen görülmekte olması gerekir.
**Uygulama:** İki dava aynı taraflar, aynı alacak ve aynı sebebe dayanıyor; birinci dava sürmektedir. İkinci davada derdestlik itirazı vardır ve mahkeme bunu kendiliğinden de gözetir.
**Sonuç:** İkinci dava derdestlik nedeniyle dava şartı yokluğundan usulden reddedilir.

## b112 · usul_yargilama · orta
**Soru:** Bir kişi, aleyhine henüz hiçbir iddiada bulunulmamış bir borcun bulunmadığının tespiti için dava açıyor. Mahkeme davayı esastan inceler mi?
**İlgili hüküm:** HMK m. 106 ve 114: Tespit davası yoluyla mahkemeden bir hakkın veya hukuki ilişkinin var olup olmadığının tespiti istenebilir; bunun için davacının bu konuda hukuki yararının bulunması gerekir. Hukuki yarar dava şartıdır.
**Şartlar:** Tespit davasında hukuki yararın güncel olması, yani davacının hukuki durumunun tehdit altında bulunması ve tespit kararının bu tehlikeyi gidermeye elverişli olması gerekir.
**Uygulama:** Davalı herhangi bir talepte bulunmamış, davacının hukuki durumunu tehdit eden bir uyuşmazlık da yoksa güncel bir hukuki yarar yoktur. Örneğin davacı aleyhine icra takibi başlatılmış olsaydı hukuki yarar doğardı.
**Sonuç:** Güncel hukuki yarar yoksa dava esasa girilmeden usulden reddedilir.

## b113 · usul_yargilama · zor
**Soru:** Ayırt etme gücüne sahip on altı yaşındaki bir genç, velisinin rızası olmadan kendi adına dava açabilir mi?
**İlgili hüküm:** HMK m. 50-51: Medeni haklardan yararlanma ehliyetine sahip olan kişi davada taraf olabilir; dava ehliyeti medeni hakları kullanma ehliyetine göre belirlenir. TMK m. 16: Ayırt etme gücüne sahip küçükler, kişiye sıkı sıkıya bağlı hakları kullanmak için yasal temsilcilerinin rızasına muhtaç değildir.
**Şartlar:** Kural olarak sınırlı ehliyetsizler davayı yasal temsilcileri aracılığıyla açar; kişiye sıkı sıkıya bağlı haklara ilişkin davalarda ise ayırt etme gücüne sahip küçük bizzat dava açabilir.
**Uygulama:** Genç bir alacak davası açacaksa veli aracılığıyla hareket etmelidir. Kişilik hakkının korunması gibi kişiye sıkı sıkıya bağlı bir hak için ise tek başına dava açabilir.
**Sonuç:** Malvarlığına ilişkin davaları velisi aracılığıyla, kişiye sıkı sıkıya bağlı haklara ilişkin davaları ise bizzat açabilir.

## b114 · usul_yargilama · orta
**Soru:** Kira tespiti, ihtiyati tedbir ve iş davaları gibi davalarda dilekçeler aşaması olağan davalardan nasıl farklıdır?
**İlgili hüküm:** HMK m. 316-317: Kanunda sayılan ve basit yargılama usulüne tabi davalarda dava dilekçesi ile cevap dilekçesi verilir; cevaba cevap ve ikinci cevap dilekçeleri verilemez. Cevap süresi dava dilekçesinin tebliğinden itibaren iki haftadır.
**Şartlar:** Basit yargılama usulü, kanunun bu usule tabi kıldığı davalarda uygulanır; çekişmesiz yargı işleri, kira bedellerinin tespiti ile iş mahkemelerindeki davalar bunlar arasındadır.
**Uygulama:** Bu davalarda taraflar yalnızca dava ve cevap dilekçesi verir; davalı cevap için iki hafta süre alır ve yargılama daha hızlı ilerler.
**Sonuç:** Basit yargılama usulünde yalnızca dava ve cevap dilekçesi verilir; cevaba cevap ve ikinci cevap dilekçesi aşaması yoktur.

## b115 · usul_yargilama · kolay
**Soru:** Bir davayı kısmen kazanan taraf, yargılama giderlerinin tamamını karşı taraftan isteyebilir mi?
**İlgili hüküm:** HMK m. 326: Kanunda yazılı haller dışında yargılama giderlerinin, aleyhine hüküm verilen taraftan alınmasına karar verilir; davada iki taraftan her biri kısmen haklı çıkarsa mahkeme yargılama giderlerini tarafların haklılık oranına göre paylaştırır.
**Şartlar:** Paylaştırma, kabul ve red oranına göre yapılır; avukatlık ücreti de aynı esasa göre belirlenir.
**Uygulama:** Talep edilen alacağın yarısı kabul edildiyse, yargılama giderlerinin yaklaşık yarısı davalıya, yarısı davacıya bırakılır.
**Sonuç:** Hayır; giderler tarafların haklılık oranına göre paylaştırılır.

## b116 · usul_yargilama · orta
**Soru:** Maddi durumu çok kötü olan bir kişi harç ve avukatlık ücretini ödeyemediği için dava açamıyor. Ne yapabilir?
**İlgili hüküm:** HMK m. 334-336: Yargılama giderlerini kendisinin ve ailesinin geçimini önemli ölçüde zorlaştırmadan ödeyemeyen kişi, talebi açıkça dayanaktan yoksun değilse adli yardımdan yararlanır. Adli yardım giderlerden geçici muafiyeti ve gerekirse avukat atanmasını kapsar.
**Şartlar:** Talep, durumu gösteren belgelerle birlikte mahkemeye yapılır; adli yardımdan yararlanan taraf davayı kaybederse giderler sonradan ondan tahsil edilebilir.
**Uygulama:** Kişi gelir durumunu gösteren belgelerle mahkemeden adli yardım talep eder; mahkeme kabul ederse harç ödemeden dava açabilir ve baro aracılığıyla avukat atanmasını isteyebilir.
**Sonuç:** Adli yardım talep ederek harç ve giderlerden geçici olarak muaf tutulabilir ve kendisine avukat atanmasını isteyebilir.

## b117 · usul_delil · orta
**Soru:** Bir kişi arkadaşına yüksek miktarda borç verdiğini yalnızca tanıklarla ispatlamak istiyor; elinde yalnızca borçlunun "parayı aldım, iade edeceğim" yazan bir mesajı var. Tanık dinlenebilir mi?
**İlgili hüküm:** HMK m. 200 ve 202: Kanunda belirtilen miktarı geçen hukuki işlemlerin senetle ispatı zorunludur. Ancak dava edilen hukuki işlemin tamamen ispatına yeterli olmamakla birlikte bu işlemi muhtemel gösteren ve karşı taraftan gelen bir belge (delil başlangıcı) varsa tanık dinlenebilir.
**Şartlar:** Delil başlangıcının karşı taraftan veya temsilcisinden gelmesi ve iddia edilen işlemi muhtemel göstermesi gerekir.
**Uygulama:** Borçlunun parayı aldığını ve iade edeceğini yazdığı mesaj, ödünç ilişkisini muhtemel gösteren ve ondan gelen bir belgedir; delil başlangıcı sayılabilir.
**Sonuç:** Mesaj delil başlangıcı kabul edilirse tanık dinlenebilir ve borcun miktarı tanıklarla tamamlanabilir.

## b118 · usul_delil · orta
**Soru:** Başka hiçbir delili olmayan bir davacı, davalıya yemin teklif ediyor. Davalı yemin etmeyi reddederse sonuç ne olur?
**İlgili hüküm:** HMK'daki yemin hükümleri: Yemin, kesin delillerdendir ve ispat yükü kendisine düşen tarafın başka delili olmadığında, karşı tarafın kendi fiiline ilişkin vakıalar için teklif edilebilir. Yemin eden taraf lehine, yemin etmekten kaçınan taraf aleyhine sonuç doğar.
**Şartlar:** Yemin konusu, yemin edecek tarafın kendi fiili veya kesin bilgisi dahilindeki bir vakıa olmalıdır; kamu düzenine ilişkin ve tarafların üzerinde serbestçe tasarruf edemeyeceği konularda yemin teklif edilemez.
**Uygulama:** Davalı yemin etmeyi reddeder veya yemin etmekten kaçınırsa, yemin konusu vakıa ispatlanmış sayılır; yemin ederse vakıa ispatlanmamış olur.
**Sonuç:** Davalı yemin etmezse o vakıa davacı lehine ispatlanmış kabul edilir.

## b119 · usul_delil · orta
**Soru:** Bir davada mahkeme, sözleşme maddesinin nasıl yorumlanacağını belirlemesi için bilirkişiye başvurmak istiyor. Bu doğru mudur? Bilirkişi raporuna itiraz süresi nedir?
**İlgili hüküm:** HMK m. 266 ve 281: Özel veya teknik bilgi gerektiren konularda bilirkişiye başvurulur; hakimin genel ve hukuki bilgisiyle çözebileceği konularda başvurulamaz. Taraflar rapora tebliğden itibaren iki hafta içinde itiraz edebilir.
**Şartlar:** Sözleşmenin hukuki yorumu hakimin görevidir; teknik bir konu (örneğin bir yapının ayıplı olup olmadığı) bilirkişi incelemesine konu olabilir.
**Uygulama:** Sözleşme maddesinin hukuki yorumu için bilirkişiye başvurulamaz; hakim bunu kendisi yapmalıdır. Teknik bir inceleme yapılırsa taraflar raporun tebliğinden itibaren iki hafta içinde itiraz edebilir.
**Sonuç:** Hukuki yorum için bilirkişiye başvurulamaz; teknik raporlara ise tebliğden itibaren iki hafta içinde itiraz edilir.

## b120 · usul_delil · kolay
**Soru:** Kiraladığı evden çıkacak olan kiracı, evi teslim ederken mevcut hasarların kendisinden kaynaklanmadığını ileride ispatlayabilmek için ne yapabilir?
**İlgili hüküm:** HMK m. 400: Hukuki yararı bulunan taraf, ileride ispat edeceği bir vakıanın tespitini dava açılmadan önce veya dava sırasında mahkemeden isteyebilir; delilin kaybolma veya ileride kullanılmasının zorlaşma tehlikesi hukuki yarar olarak kabul edilir.
**Şartlar:** Tespit talebi dilekçeyle yapılır; hukuki yararın varlığı gösterilmelidir.
**Uygulama:** Teslimden sonra evin durumu değişebileceği için kiracının hasarların mevcut halini tespit ettirmekte hukuki yararı vardır; sulh hukuk mahkemesinden keşif ve bilirkişi incelemesiyle delil tespiti isteyebilir.
**Sonuç:** Kiracı, teslim öncesinde mahkemeden delil tespiti isteyerek evin mevcut durumunu belgeleyebilir.

## b121 · gecici_hukuki_koruma · zor
**Soru:** Alacaklı, borçlunun davayı sürüncemede bırakırken tek taşınmazını satmaya hazırlandığını öğreniyor. Satışı önlemek için ne isteyebilir ve hangi sürelere uymalıdır?
**İlgili hüküm:** HMK m. 389 ve 397: Hakkın elde edilmesinin önemli ölçüde zorlaşacağı ya da imkânsızlaşacağı endişesi varsa uyuşmazlık konusu hakkında ihtiyati tedbir verilebilir; dava açılmadan alınan tedbirde iki hafta içinde dava açılmazsa tedbir kendiliğinden kalkar.
**Şartlar:** Tedbir isteyen kural olarak teminat gösterir. Tedbir uyuşmazlık konusu hakkında olmalıdır; salt para alacağı için ihtiyati haciz kullanılır. Tedbire itiraz süresi bir haftadır.
**Uygulama:** Uyuşmazlık taşınmazın kendisine ilişkinse (örneğin tapu iptali) tapuya satış yasağı şeklinde tedbir istenir; yalnızca para alacağı varsa ihtiyati haciz istenir.
**Sonuç:** Taşınmaz uyuşmazlığında tapuya ihtiyati tedbir konulabilir ve dava öncesi tedbirde iki hafta içinde dava açılır; para alacağında doğru yol ihtiyati hacizdir.

## b122 · usul_kanun_yollari · orta
**Soru:** Asliye hukuk mahkemesinin verdiği bir karara karşı istinafa başvurmak isteyen taraf, kararın kendisine tebliğinden sonra ne kadar süre içinde başvurmalıdır?
**İlgili hüküm:** HMK m. 345: İstinaf yoluna başvuru süresi iki haftadır; bu süre ilamın usulen taraflardan her birine tebliğiyle işlemeye başlar.
**Şartlar:** Kararın istinaf edilebilir olması, yani kanundaki kesinlik sınırının üzerinde ve kesin olmayan bir karar olması gerekir; parasal sınırlar her yıl yeniden belirlenir.
**Uygulama:** Taraf, gerekçeli kararın kendisine tebliğinden itibaren iki hafta içinde istinaf dilekçesini kararı veren mahkemeye ya da başka bir yer mahkemesine verir.
**Sonuç:** İstinaf süresi ilamın tebliğinden itibaren iki haftadır.

## b123 · usul_kanun_yollari · orta
**Soru:** Bölge adliye mahkemesi hukuk dairesinin verdiği karara karşı temyiz süresi nedir ve hangi kararlar temyiz edilemez?
**İlgili hüküm:** HMK m. 361-362: Bölge adliye mahkemesi hukuk dairelerinden verilen nihai kararlara karşı temyiz yoluna başvurulabilir; temyiz süresi ilamın taraflara tebliğinden itibaren bir aydır. Kanunda sayılan ve miktar veya değeri belirli bir sınırı geçmeyen davalara ilişkin kararlar ile bazı özel kararlar temyiz edilemez.
**Şartlar:** Temyiz edilebilirlik sınırı her yıl yeniden değerleme oranında güncellenir; kesin kararlar için temyiz yolu kapalıdır.
**Uygulama:** Taraf, bölge adliye mahkemesi kararının tebliğinden itibaren bir ay içinde temyiz dilekçesi verir; karar parasal sınırın altındaysa temyiz edilemez ve kesinleşir.
**Sonuç:** Temyiz süresi tebliğden itibaren bir aydır; kanundaki parasal sınırın altında kalan kararlar temyiz edilemez.

## b124 · usul_kanun_yollari · zor
**Soru:** Kesinleşmiş bir alacak davasında, karara esas alınan senedin sahte olduğu ceza mahkemesi kararıyla anlaşılıyor. Davayı kaybeden taraf ne yapabilir ve ne kadar süresi vardır?
**İlgili hüküm:** HMK m. 374-377: Kesin olarak verilen hükümlere karşı kanunda sayılan sebeplerle yargılamanın iadesi istenebilir; hükmün dayandığı senedin sahte olduğuna karar verilmiş olması bu sebeplerdendir. Süre, iade sebebinin öğrenildiği günden itibaren üç ay ve her halde hükmün kesinleşmesinden itibaren on yıldır.
**Şartlar:** Kararın kesinleşmiş olması ve kanunda sayılan iade sebeplerinden birinin bulunması gerekir; talep kararı veren mahkemeye yapılır.
**Uygulama:** Sahteliğe ilişkin ceza kararı kesinleşmiş ve taraf bunu öğrenmiştir; öğrenmeden itibaren üç ay içinde kararı veren mahkemeye yargılamanın iadesi dilekçesi verir.
**Sonuç:** Yargılamanın iadesi isteyebilir; öğrenmeden itibaren üç ay ve her halde kesinleşmeden itibaren on yıl içinde başvurmalıdır.

## b125 · usul_sure_tebligat · orta
**Soru:** Cevap dilekçesi süresi adli tatil sırasında doluyorsa davalı süresini kaybeder mi?
**İlgili hüküm:** HMK m. 102-104: Adli tatil her yıl 20 Temmuz'da başlar ve 31 Ağustos'ta sona erer. Adli tatile tabi işlerde, tatil sırasında dolacak süreler tatilin bittiği günden itibaren bir hafta uzatılmış sayılır.
**Şartlar:** Kanunda adli tatilde de görülebileceği belirtilen işler (ihtiyati tedbir, nafaka, delil tespiti gibi) bu uzamadan yararlanmaz.
**Uygulama:** Olağan bir alacak davasında cevap süresi tatil içinde dolarsa, süre 31 Ağustos'tan itibaren bir hafta uzar; davalı bu süre içinde cevap dilekçesini verebilir.
**Sonuç:** Süre kaybedilmez; adli tatil bitiminden itibaren bir hafta uzamış sayılır.

## b126 · usul_sure_tebligat · orta
**Soru:** Bir karar Salı günü tebliğ edildi ve iki haftalık itiraz süresi var. Süre hangi gün biter, son gün resmi tatile denk gelirse ne olur?
**İlgili hüküm:** HMK m. 92-93: Hafta olarak belirlenen sürelerde süre, başladığı güne son haftada karşılık gelen günün tatil saatinde sona erer. Sürenin son günü resmi tatile rastlarsa süre, tatili izleyen ilk iş gününün tatil saatinde biter.
**Şartlar:** Gün olarak belirlenen sürelerde ilk gün hesaba katılmaz; hafta ve aylık sürelerde ise başlangıç gününe karşılık gelen gün esas alınır.
**Uygulama:** Salı günü tebliğ edilen kararda iki haftalık süre, iki hafta sonraki Salı günü mesai bitiminde sona erer. O Salı resmi tatilse süre ertesi iş günü mesai bitiminde biter.
**Sonuç:** Süre iki hafta sonraki Salı günü mesai saati bitiminde dolar; o gün tatilse izleyen ilk iş gününe uzar.

## b127 · usul_sure_tebligat · orta
**Soru:** Tebligat memuru muhatabı ve evdeki kimseyi bulamadığında ne yapar? Tebliğ hangi tarihte yapılmış sayılır?
**İlgili hüküm:** 7201 sayılı Tebligat Kanunu m. 21: Muhatap veya tebliğ yapılabilecek kimse gösterilen adreste bulunmazsa, tebliğ memuru tebliğ olunacak evrakı o yerin muhtarına veya ihtiyar heyeti üyelerinden birine teslim eder; tebliğ olunan kimsenin adresine ihbarname yapıştırır ve en yakın komşuya haber verir.
**Şartlar:** Muhatabın adreste geçici olarak bulunmadığının araştırılması ve tutanağa yazılması gerekir; adres muhatabın adres kayıt sistemindeki adresiyse muhatabın adreste bulunmama sebebi araştırılmaksızın aynı yol izlenir.
**Uygulama:** Memur evrakı muhtara bırakır, kapıya ihbarname yapıştırır ve komşuya haber verir; tebliğ ihbarnamenin kapıya yapıştırıldığı tarihte yapılmış sayılır.
**Sonuç:** Evrak muhtara bırakılır ve kapıya ihbarname yapıştırılır; tebliğ ihbarnamenin yapıştırıldığı tarihte yapılmış sayılır.

## b128 · usul_sure_tebligat · kolay
**Soru:** Elektronik tebligat adresine gönderilen bir karar ne zaman tebliğ edilmiş sayılır?
**İlgili hüküm:** 7201 sayılı Tebligat Kanunu m. 7/a ve ilgili yönetmelik: Elektronik yolla tebligatta tebliğ, muhatabın elektronik adresine ulaştığı tarihi izleyen beşinci günün sonunda yapılmış sayılır.
**Şartlar:** Elektronik tebligat adresinin bulunması ve gönderinin bu adrese ulaşması gerekir; muhatabın tebligatı daha erken açması süreyi değiştirmez.
**Uygulama:** Karar 3 Mayıs'ta elektronik adrese ulaşmışsa, izleyen beşinci gün olan 8 Mayıs'ın sonunda tebliğ edilmiş sayılır ve kanun yolu süreleri bu tarihten başlar.
**Sonuç:** Elektronik tebligat, adrese ulaştığı tarihi izleyen beşinci günün sonunda yapılmış sayılır.

## b129 · usul_yargilama · orta
**Soru:** Davacı dava sürerken davasından vazgeçmek istiyor. Bunu yaparsa aynı talepli davayı daha sonra yeniden açabilir mi?
**İlgili hüküm:** HMK m. 307-311: Feragat, davacının talep sonucundan kısmen veya tamamen vazgeçmesidir; hüküm kesinleşinceye kadar dilekçeyle veya duruşmada sözlü olarak yapılabilir ve kesin hükmün hukuki sonuçlarını doğurur.
**Şartlar:** Feragat kayıtsız ve şartsız olmalıdır; karşı tarafın kabulüne gerek yoktur. Feragat eden taraf, aleyhine hüküm verilmiş gibi yargılama giderlerini öder.
**Uygulama:** Davacı feragat ederse dava, kesin hüküm gibi sona erer; aynı taraflar arasında aynı konu ve sebeple yeniden dava açılamaz.
**Sonuç:** Feragatten sonra aynı davayı yeniden açamaz; feragat kesin hüküm gibi sonuç doğurur.

## b130 · usul_yargilama · orta
**Soru:** Bir sigorta şirketi, sigortalısı aleyhine açılan tazminat davasında sigortalının kazanmasını istiyor. Davaya nasıl katılabilir?
**İlgili hüküm:** HMK m. 66-68: Üçüncü kişi, taraflardan birinin yanında davaya katılmakta hukuki yararı varsa, tahkikat sona erinceye kadar fer'i müdahil olarak davaya katılabilir. Fer'i müdahil, katıldığı tarafın işlem ve açıklamalarına aykırı olmamak şartıyla onun yararına usul işlemlerini yapabilir.
**Şartlar:** Hukuki yarar ve talebin tahkikat sona ermeden yapılması gerekir; fer'i müdahil davada taraf sıfatını kazanmaz.
**Uygulama:** Sigortalı davayı kaybederse sigorta şirketinin rücu ve ödeme yükümlülüğü doğacağından şirketin hukuki yararı vardır; şirket sigortalının yanında fer'i müdahil olarak davaya katılabilir.
**Sonuç:** Sigorta şirketi, tahkikat bitmeden sigortalısının yanında fer'i müdahil olarak davaya katılabilir.

## b131 · icra · zor
**Soru:** Borçlu, adi bir alacak için başlatılan ilamsız icra takibinde ödeme emrine yedinci gün itiraz ediyor. Takip ne olur ve alacaklının hangi yolları vardır?
**İlgili hüküm:** İİK m. 62 ve 66-68: Borçlu ödeme emrine tebliğden itibaren yedi gün içinde itiraz edebilir ve itiraz takibi durdurur. Alacaklı, altı ay içinde icra mahkemesinden itirazın kaldırılmasını ya da bir yıl içinde genel mahkemede itirazın iptalini isteyebilir.
**Şartlar:** İtirazın kaldırılması için imzası ikrar edilmiş adi senet gibi kanuni nitelikte bir belge gerekir. İtirazın iptali davasında itiraz haksız çıkarsa borçlu, alacağın yüzde yirmisinden az olmamak üzere icra inkâr tazminatı öder.
**Uygulama:** Yedinci gün yapılan itiraz süresindedir ve takip durur. Alacaklının imzalı bir senedi varsa icra mahkemesine; böyle bir belgesi yoksa genel mahkemeye başvurmalıdır.
**Sonuç:** Takip durur; alacaklı belgesi varsa altı ay içinde itirazın kaldırılmasını, yoksa bir yıl içinde itirazın iptali davasını açabilir.

## b132 · icra · orta
**Soru:** Bono nedeniyle kambiyo senetlerine özgü haciz yoluyla takip başlatılan borçlu itiraz etmek istiyor. Süresi nedir, itiraz takibi durdurur mu?
**İlgili hüküm:** İİK m. 168-169: Kambiyo senetlerine dayalı takipte borçlu, ödeme emrinin tebliğinden itibaren beş gün içinde borca itirazını icra mahkemesine yapmalıdır. Borca itiraz kendiliğinden takibi durdurmaz; icra mahkemesi itirazı ciddi bulursa takibin geçici olarak durdurulmasına karar verebilir.
**Şartlar:** İtiraz icra dairesine değil icra mahkemesine yapılır; imzaya itiraz ve borca itiraz ayrı ayrı ileri sürülebilir.
**Uygulama:** Borçlu tebliğden itibaren beş gün içinde icra mahkemesine başvurmalı; takibin durması için ayrıca mahkemeden tedbir istemelidir.
**Sonuç:** Borçlu beş gün içinde icra mahkemesine itiraz etmelidir; itiraz takibi kendiliğinden durdurmaz.

## b133 · icra · orta
**Soru:** İcra memuru, borçlunun geçimi için zorunlu olan buzdolabı ve çamaşır makinesini haczediyor. Borçlu ne yapabilir, hangi süre içinde?
**İlgili hüküm:** İİK m. 82 ve 16: Borçlunun ve ailesinin zaruri ev eşyası gibi kanunda sayılan mallar haczedilemez. İcra memurunun işlemlerine karşı, işlemin öğrenildiği tarihten itibaren yedi gün içinde icra mahkemesine şikâyet yoluna gidilebilir.
**Şartlar:** Haczedilmezlik iddiası şikâyet yoluyla ileri sürülür; haczedilmezlik hakkından önceden feragat edilemez.
**Uygulama:** Buzdolabı ve çamaşır makinesi günümüzde zaruri ev eşyası kabul edilmektedir; borçlu haczi öğrendiği tarihten itibaren yedi gün içinde icra mahkemesine şikâyette bulunarak haczin kaldırılmasını ister.
**Sonuç:** Borçlu öğrenmeden itibaren yedi gün içinde icra mahkemesine şikâyet ederek haczin kaldırılmasını isteyebilir.

## b134 · icra · zor
**Soru:** Borçlu olmadığı bir senet nedeniyle hakkında takip başlatılan ve takip durdurulamadığı için parayı ödemek zorunda kalan kişi ne yapabilir?
**İlgili hüküm:** İİK m. 72: Borçlu, icra takibinden önce veya sonra borçlu olmadığının tespiti için menfi tespit davası açabilir. Takip kesinleştiği için parayı icra dairesine ödemek zorunda kalan borçlu, ödeme tarihinden itibaren bir yıl içinde paranın geri alınması için istirdat davası açabilir.
**Şartlar:** İstirdat davası için paranın cebri icra tehdidi altında ödenmiş olması ve bir yıllık sürenin geçirilmemiş olması gerekir; ispat yükü borçlu olmadığını iddia edendedir.
**Uygulama:** Kişi ödemeyi icra baskısıyla yaptığı için ödeme tarihinden itibaren bir yıl içinde istirdat davası açarak borçlu olmadığını ispatlar ve ödediği parayı geri ister.
**Sonuç:** Ödemeden itibaren bir yıl içinde istirdat davası açarak ödediği parayı geri isteyebilir.

## b135 · icra · orta
**Soru:** Kiracı birikmiş kiraları ödemiyor; kiraya veren dava açmadan icra yoluyla hem kirayı tahsil etmek hem de kiracıyı tahliye ettirmek istiyor. Bu mümkün müdür?
**İlgili hüküm:** İİK m. 269 ve devamı: Kira alacağı için yapılan takipte kiracıya, borcu otuz gün içinde ödemesi, aksi halde icra mahkemesinden tahliyesinin isteneceği ihtarını içeren ödeme emri gönderilir; kiracının itirazı yedi gün içinde yapılır.
**Şartlar:** Kira sözleşmesinin varlığı ve kira bedelinin muaccel olması gerekir; kiracı otuz gün içinde ödemezse kiraya veren icra mahkemesinden tahliye isteyebilir.
**Uygulama:** Kiraya veren tahliye talepli icra takibi başlatır; kiracı ödeme emrine yedi gün içinde itiraz etmez ve otuz gün içinde borcu ödemezse kiraya veren icra mahkemesinde tahliye kararı ister.
**Sonuç:** Mümkündür; tahliye talepli icra takibinde kiracı otuz gün içinde ödemezse icra mahkemesinden tahliye kararı alınabilir.

## b136 · icra · zor
**Soru:** Vadesi gelmiş ve rehinle güvence altına alınmamış bir para alacağı olan alacaklı, borçlunun mallarını kaçırmasından endişe ediyor. Hangi geçici korumayı isteyebilir ve sonra ne yapmalıdır?
**İlgili hüküm:** İİK m. 257 ve 264: Rehinle temin edilmemiş ve vadesi gelmiş bir para borcu için alacaklı ihtiyati haciz isteyebilir. Dava veya takip öncesi alınan ihtiyati haczi uygulatan alacaklı, uygulamadan itibaren yedi gün içinde takip yapmalı ya da dava açmalıdır.
**Şartlar:** Alacaklı kural olarak teminat gösterir; vadesi gelmemiş borçlarda ihtiyati haciz ancak borçlunun belirli bir yerleşim yerinin olmaması veya mallarını kaçırma hazırlığı gibi hallerde mümkündür.
**Uygulama:** Alacaklı mahkemeden ihtiyati haciz kararı alıp borçlunun banka hesaplarına ve taşınmazlarına haciz koydurur; ardından yedi gün içinde icra takibi başlatır veya dava açar, aksi halde haciz kalkar.
**Sonuç:** İhtiyati haciz isteyebilir; haczin uygulanmasından itibaren yedi gün içinde takip veya dava açmalıdır.

## b137 · is_hukuku · kolay
**Soru:** Üç yıldır aynı işyerinde çalışan bir işçinin belirsiz süreli iş sözleşmesini fesheden işveren, ne kadar önceden bildirimde bulunmalıdır?
**İlgili hüküm:** 4857 sayılı İş Kanunu m. 17: Belirsiz süreli iş sözleşmelerinde bildirim süreleri işi altı aydan az sürmüş işçi için iki hafta, altı aydan bir buçuk yıla kadar sürmüş işçi için dört hafta, bir buçuk yıldan üç yıla kadar sürmüş işçi için altı hafta, üç yıldan fazla sürmüş işçi için sekiz haftadır.
**Şartlar:** Bildirim süresine uymayan taraf, bu süreye ait ücret tutarında ihbar tazminatı öder; işveren bildirim süresine ait ücreti peşin ödeyerek sözleşmeyi hemen feshedebilir.
**Uygulama:** İşçinin kıdemi tam olarak üç yıl ise altı haftalık, üç yılı aşmışsa sekiz haftalık bildirim süresi uygulanır.
**Sonuç:** Kıdem üç yılı aşmışsa sekiz hafta önceden bildirim yapılmalı ya da bu sürenin ücreti ihbar tazminatı olarak ödenmelidir.

## b138 · is_hukuku · orta
**Soru:** Haftalık 45 saati aşan çalışmalar için işçiye ne ödenmelidir ve yıllık sınır nedir?
**İlgili hüküm:** 4857 sayılı İş Kanunu m. 41 ve 63: Genel bakımdan çalışma süresi haftada en çok 45 saattir; bu süreyi aşan çalışmalar fazla çalışmadır. Her bir saat fazla çalışma için verilecek ücret, normal çalışma ücretinin saat başına düşen miktarının yüzde elli yükseltilmesiyle ödenir ve fazla çalışma süresi yılda 270 saatten fazla olamaz.
**Şartlar:** Fazla çalışma için işçinin onayı gerekir; işçi isterse fazla çalıştığı her saat karşılığında bir saat otuz dakika serbest zaman kullanabilir.
**Uygulama:** Haftada 50 saat çalışan işçinin 5 saati fazla çalışmadır; bu saatler için normal saat ücretinin yüzde elli fazlası ödenir.
**Sonuç:** Fazla çalışılan her saat için normal saat ücretinin yüzde elli fazlası ödenir; yıllık fazla çalışma 270 saati geçemez.

## b139 · is_hukuku · kolay
**Soru:** Yedi yıldır aynı işyerinde çalışan otuz beş yaşındaki bir işçinin yıllık ücretli izni kaç gündür?
**İlgili hüküm:** 4857 sayılı İş Kanunu m. 53: Hizmet süresi bir yıldan beş yıla kadar olanlara on dört günden, beş yıldan fazla on beş yıldan az olanlara yirmi günden, on beş yıl ve daha fazla olanlara yirmi altı günden az yıllık ücretli izin verilemez; on sekiz ve daha küçük yaştaki işçilerle elli ve daha yukarı yaştaki işçilere verilecek izin yirmi günden az olamaz.
**Şartlar:** Bu süreler asgari sürelerdir; iş sözleşmesi veya toplu iş sözleşmesiyle artırılabilir.
**Uygulama:** İşçinin kıdemi beş ile on beş yıl arasındadır ve yaşı özel kurala girmez.
**Sonuç:** İşçinin yıllık ücretli izni en az yirmi gündür.

## b140 · is_hukuku · orta
**Soru:** İşveren tarafından haklı bir neden gösterilmeden işten çıkarılan ve on ay çalışmış bir işçi kıdem tazminatı alabilir mi?
**İlgili hüküm:** 1475 sayılı İş Kanunu m. 14: İşçinin kıdem tazminatına hak kazanabilmesi için en az bir yıl çalışmış olması ve sözleşmenin kanunda sayılan hallerden biriyle (örneğin işveren tarafından ahlak ve iyiniyet kurallarına aykırılık dışındaki bir nedenle feshedilmesi) sona ermesi gerekir; her tam yıl için otuz günlük giydirilmiş ücret tutarında tazminat ödenir.
**Şartlar:** Bir yıllık kıdem şartı ve kanunda sayılan sona erme sebeplerinden birinin bulunması birlikte aranır.
**Uygulama:** İşçi on ay çalışmıştır; fesih işverenden gelse bile bir yıllık asgari çalışma süresi dolmamıştır.
**Sonuç:** Kıdem tazminatı alamaz; ancak bildirim süresine uyulmamışsa ihbar tazminatı isteyebilir.
