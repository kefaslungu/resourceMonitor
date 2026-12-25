# Kaynak İzleme

* Yazarlar: Alex Hall, Joseph Lee, Kefas Lungu, Beqa Gozalishvili, Ethin Probst, Kevin Derome ve NVDA'ya katkıda bulunan diğer kişiler

Bu eklenti, CPU yükü, bellek kullanımı ve diğer kaynak kullanımları hakkında bilgi verir.

## Kısayollar

Tüm komutlar isteğe bağlı konuşma modunu destekler.

* NVDA+Shift+E: Kaynak İzleme komut katmanına girer. İki kipi vardır:
	* Kilit (yüksek bip sesi): Katman giriş komutuna bir kez basıldığında, Escape tuşuna veya katman kipinde tanımlanmamış bir tuşa (aşağıya bakınız) basılana kadar katman kipi aktif kalır. Katman kipinde tanımlanmamış tuşlar uygulamaya iletilir.
	* Rapor (düşük bip sesi): Kaynak kullanım bilgisi komutunu çalıştırmak, bilgiyi duyuracak ve katman kipinden çıkacaktır. Katman kipini kilitlemek için komut katmanı giriş tuşuna art arda basın.

Aşağıdaki katman komutları, bireysel kaynak kullanım bilgilerini elde etmek için kullanılabilir:

* Aralık: Kullanılan RAM (fiziksel bellek) ve ortalama işlemci yükü de dahil olmak üzere genel kaynak kullanım bilgileri.
* C: CPU (ortalama işlemci yükü ve çok çekirdekli CPU'lar varsa her bir çekirdeğin yükü)
* D: diskler (sabit (dahili), çıkarılabilir ve ağ sürücülerinin kullanılan ve toplam alanı)
* G (güvenli modda kullanılamaz): grafik işlem birimi (GPU) kullanımı ve sıcaklığı (varsa)
* Shift+G (güvenli modda kullanılamaz): GPU bellek kullanımı
* M: Bellek (hem fiziksel hem de sanal RAM için kullanılan ve toplam alan)
* N: network traffic (send and receive rates for each active network interface)
* O: işletim sistemi (Windows sürümü, CPU mimarisi ve tam derleme numarası (build.revision))
* U: sistem çalışma süresi
* W: Wi-Fi (ağ adı (SSID), sinyal gücü, güvenlik modu veya mevcut değilse SSID yok)

Katmana girmeden önce tek tek kaynak bilgilerini duyurmak için kısayollar da atayabilirsiniz (özel komutlar atamak için NVDA menüsü/Tercihler/Girdi hareketleri bölümüne gidin).

## Kullanım notları

Bu eklenti görev yöneticisi ya da sistem bilgisiyle ilgili başka uygulamaların yerine geçmez. Yanısıra, aşağıdakileri de not edin:

* Kaynak komutlarına iki kez basmak veya Control+NVDA+X tuşlarına basmak, kaynak kullanım bilgilerini panoya kopyalar (Control+NVDA+X tuşlarına basmak, en son söylenen kaynak bilgilerini kopyalar).
* Eklenti güvenli ekranlarda çalıştırılıyorsa kaynak bilgileri panoya kopyalanamaz.
* CPU kullanımı, fiziksel çekirdekler için değil, mantıksal işlemciler için verilmektedir. Bu durum, CPU sayısının CPU çekirdek sayısının iki katı olduğu Hyper-Threading özelliğine sahip işlemcilerde fark edilir. Bazı yeni bilgisayarlarda, tüm CPU çekirdeklerinde Hyper-Threading etkinleştirilmemiş olabilir.
* Büyük dosyaların kopyalanması veya ağ sürücülerinin bulunması gibi yoğun disk etkinliği söz konusu olduğunda, disk kullanım bilgilerinin alınmasında gecikmeler yaşanabilir.
* Ağ trafiği saniyede bayt cinsinden bildirilir ve yerel ağ trafiğini de içerir. Komutun bildirilmesi yaklaşık yarım saniye sürer. Başka bir tuşa basmak işlemi iptal eder.
* VPN ve sanal arayüzler, başka bir arayüzden de geçen trafiği bildirebilir.
* NVDA, kablosuz ağlara bağlanırken veya bağlantıyı keserken bir ses çıkaracak ve bir mesaj bildirecektir. Bu davranışı nasıl değiştireceğinizi bir sonraki bölümde görebilirsiniz.
* Windows 11'de, daha yeni NVDA kurulumlarında Wi-Fi komutu ilk kez çalıştırıldığında bir konum erişim izni iletişim kutusu görüntülenebilir. Devam etmek için "İzin ver" seçeneğini belirleyin.
* NVDA, çoklu GPU kurulumları gibi bağlı tüm GPU'lar için GPU bilgilerini bildirebilir. Nvidia GPU'lar için GPU sıcaklığı bilgisi mevcuttur.
* Windows sürüm raporlamasında işlemci mimarisi bilgisi açıklanırken, "AMD64" 64-bit (x64) Intel ve AMD işlemcilerini ifade eder. Bu bilgi, kullanılan gerçek işlemcinin adını ifade etmez.
* Eklentinin Windows 10/11 LTSC'ye yüklenmesi desteklenmemektedir.

## Ayarlar

NVDA ayarlar iletişim kutusunda Kaynak İzleme kategorisi altında aşağıdaki ayarları yapılandırabilirsiniz:

* Komut katmanı tuşuna basıldığında Kaynak İzleme katmanını kilitle: bir kez (varsayılan, katman kipini kilitle) veya sürekli (bir kez basıldığında kaynak bilgisi bir kez duyurulur, sürekli basıldığında katman kipi kilitlenir) seçeneklerinden birini seçin.
* GPU sıcaklık birimi: GPU bilgileri kapsamında bildirilen sıcaklık birimini seçin (Santigrat veya Fahrenheit).
* Wi-Fi bağlanma/kesilme bildirimi: NVDA'nın Wi-Fi bağlantı/kesme bildirimlerini nasıl bildirmesi gerektiğini seçin (kapalı, mesaj, ses, hem mesaj hem ses).
* Veri birimi gösterimi: Bellek, disk kullanımı ve ağ trafiği için birimlerin nasıl raporlanacağını seçin (varsayılan: alternatif, KB/MB/...).

Her eklenti sürümü arasında yapılan değişikliklerin listesi için [eklenti sürümleri için changelogs][1] belgesine bakın.

[1]: https://github.com/kefaslungu/resourceMonitor/blob/main/changes.md
