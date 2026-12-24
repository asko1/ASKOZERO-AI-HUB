import type { AppLocale } from "./localization";

export interface ModelManagerCopy {
  title: string;
  description: string;
  scan: string;
  scanning: string;
  chooseFolder: string;
  count: string;
  empty: string;
  scanFailed: string;
  useForProfile: string;
  noProfile: string;
  notVerified: string;
  modified: string;
  selectedRoots: string;
  runtimeTest: string;
  runtimeTesting: string;
  runtimeVerified: string;
  runtimeTestFailed: string;
  runtimeTestHint: string;
  saveBeforeRuntimeTest: string;
  runtimeTestSelectModel: string;
}

const COPY: Record<AppLocale, ModelManagerCopy> = {
  en: {
    title: "Local model inventory", description: "Read-only scan of folders you select or have already configured. Files are never moved, renamed, or deleted.",
    scan: "Scan model files", scanning: "Scanning…", chooseFolder: "Choose folder", count: "model files found", empty: "No supported model files were found in the selected folders.",
    scanFailed: "The selected folders could not be scanned. Check that they exist and are accessible.", useForProfile: "Use path in active profile", noProfile: "Select a model profile to use a file path.",
    notVerified: "File discovery does not verify engine compatibility or successful loading. Run the model assessment before starting it.", modified: "Modified", selectedRoots: "Scanned folders",
    runtimeTest: "Verify real generation", runtimeTesting: "Testing generation…", runtimeVerified: "Generation verified", runtimeTestFailed: "Generation test failed", runtimeTestHint: "Sends a short, private test prompt to the selected endpoint. The response is not added to chat history.",
    saveBeforeRuntimeTest: "Save the profile changes before running the generation test.",
    runtimeTestSelectModel: "Select a model in this connection before testing generation.",
  },
  zh: {
    title: "本地模型清单", description: "只读扫描您选择或已配置的文件夹。不会移动、重命名或删除文件。", scan: "扫描模型文件", scanning: "正在扫描…", chooseFolder: "选择文件夹", count: "个模型文件", empty: "所选文件夹中未找到支持的模型文件。", scanFailed: "无法扫描所选文件夹。请检查文件夹是否存在且可访问。", useForProfile: "在当前配置中使用此路径", noProfile: "请选择模型配置以使用文件路径。", notVerified: "发现文件不代表引擎兼容或模型已成功加载。启动前请先进行模型评估。", modified: "修改时间", selectedRoots: "已扫描文件夹",
    runtimeTest: "验证实际生成", runtimeTesting: "正在测试生成…", runtimeVerified: "生成已验证", runtimeTestFailed: "生成测试失败", runtimeTestHint: "向所选端点发送简短测试提示。响应不会添加到聊天记录。",
    saveBeforeRuntimeTest: "请先保存配置更改，然后再运行生成测试。",
    runtimeTestSelectModel: "请先在此连接中选择一个模型，再测试生成。",
  },
  hi: {
    title: "स्थानीय मॉडल सूची", description: "केवल आपके चुने या पहले से कॉन्फ़िगर किए गए फ़ोल्डरों को पढ़कर स्कैन करता है। फ़ाइलें कभी स्थानांतरित, नाम बदली या हटाई नहीं जातीं।", scan: "मॉडल फ़ाइलें स्कैन करें", scanning: "स्कैन हो रहा है…", chooseFolder: "फ़ोल्डर चुनें", count: "मॉडल फ़ाइलें मिलीं", empty: "चुने गए फ़ोल्डरों में कोई समर्थित मॉडल फ़ाइल नहीं मिली।", scanFailed: "चुने गए फ़ोल्डरों को स्कैन नहीं किया जा सका। उनका अस्तित्व और पहुँच जाँचें।", useForProfile: "सक्रिय प्रोफ़ाइल में पथ उपयोग करें", noProfile: "फ़ाइल पथ उपयोग करने के लिए मॉडल प्रोफ़ाइल चुनें।", notVerified: "फ़ाइल मिलना इंजन संगतता या सफल लोडिंग की पुष्टि नहीं करता। शुरू करने से पहले मॉडल आकलन चलाएँ।", modified: "संशोधित", selectedRoots: "स्कैन किए गए फ़ोल्डर",
    runtimeTest: "वास्तविक जनरेशन जाँचें", runtimeTesting: "जनरेशन जाँचा जा रहा है…", runtimeVerified: "जनरेशन सत्यापित", runtimeTestFailed: "जनरेशन परीक्षण विफल", runtimeTestHint: "चुने गए endpoint को छोटा निजी परीक्षण संकेत भेजता है। उत्तर चैट इतिहास में नहीं जोड़ा जाता।",
    saveBeforeRuntimeTest: "जनरेशन परीक्षण चलाने से पहले प्रोफ़ाइल परिवर्तन सहेजें।",
    runtimeTestSelectModel: "जनरेशन जाँचने से पहले इस कनेक्शन में एक मॉडल चुनें।",
  },
  es: {
    title: "Inventario de modelos locales", description: "Explora en modo de solo lectura las carpetas seleccionadas o configuradas. Nunca mueve, renombra ni elimina archivos.", scan: "Buscar archivos de modelo", scanning: "Buscando…", chooseFolder: "Elegir carpeta", count: "archivos de modelo encontrados", empty: "No se encontraron archivos de modelo compatibles en las carpetas seleccionadas.", scanFailed: "No se pudieron explorar las carpetas. Compruebe que existen y que tiene acceso.", useForProfile: "Usar la ruta en el perfil activo", noProfile: "Seleccione un perfil de modelo para usar una ruta.", notVerified: "Encontrar un archivo no confirma la compatibilidad del motor ni que se haya cargado. Evalúe el modelo antes de iniciarlo.", modified: "Modificado", selectedRoots: "Carpetas exploradas",
    runtimeTest: "Verificar generación real", runtimeTesting: "Probando generación…", runtimeVerified: "Generación verificada", runtimeTestFailed: "Falló la prueba de generación", runtimeTestHint: "Envía una solicitud de prueba breve y privada al endpoint seleccionado. La respuesta no se añade al historial del chat.",
    saveBeforeRuntimeTest: "Guarde los cambios del perfil antes de ejecutar la prueba de generación.",
    runtimeTestSelectModel: "Selecciona un modelo en esta conexión antes de probar la generación.",
  },
  ar: {
    title: "فهرس النماذج المحلية", description: "يفحص المجلدات التي تختارها أو أعددتها مسبقاً للقراءة فقط. لا ينقل الملفات أو يعيد تسميتها أو يحذفها.", scan: "فحص ملفات النماذج", scanning: "جارٍ الفحص…", chooseFolder: "اختيار مجلد", count: "ملف نموذج تم العثور عليه", empty: "لم يتم العثور على ملفات نماذج مدعومة في المجلدات المحددة.", scanFailed: "تعذر فحص المجلدات المحددة. تحقق من وجودها وإمكانية الوصول إليها.", useForProfile: "استخدام المسار في الملف النشط", noProfile: "اختر ملف نموذج لاستخدام مسار الملف.", notVerified: "العثور على ملف لا يؤكد توافق المحرك أو نجاح التحميل. قيّم النموذج قبل تشغيله.", modified: "تاريخ التعديل", selectedRoots: "المجلدات التي تم فحصها",
    runtimeTest: "التحقق من التوليد الفعلي", runtimeTesting: "جارٍ اختبار التوليد…", runtimeVerified: "تم التحقق من التوليد", runtimeTestFailed: "فشل اختبار التوليد", runtimeTestHint: "يرسل طلب اختبار قصيراً وخاصاً إلى نقطة الاتصال المحددة. لا تتم إضافة الرد إلى سجل المحادثة.",
    saveBeforeRuntimeTest: "احفظ تغييرات الملف الشخصي قبل تشغيل اختبار التوليد.",
    runtimeTestSelectModel: "اختر نموذجًا في هذا الاتصال قبل اختبار التوليد.",
  },
  fr: {
    title: "Inventaire des modèles locaux", description: "Analyse en lecture seule les dossiers sélectionnés ou déjà configurés. Les fichiers ne sont jamais déplacés, renommés ou supprimés.", scan: "Analyser les fichiers de modèle", scanning: "Analyse…", chooseFolder: "Choisir un dossier", count: "fichiers de modèle trouvés", empty: "Aucun fichier de modèle pris en charge dans les dossiers sélectionnés.", scanFailed: "Impossible d'analyser les dossiers sélectionnés. Vérifiez leur existence et leur accessibilité.", useForProfile: "Utiliser le chemin dans le profil actif", noProfile: "Sélectionnez un profil de modèle pour utiliser un chemin.", notVerified: "La découverte d'un fichier ne confirme ni la compatibilité du moteur ni le chargement réussi. Évaluez le modèle avant de le lancer.", modified: "Modifié", selectedRoots: "Dossiers analysés",
    runtimeTest: "Vérifier la génération réelle", runtimeTesting: "Test de génération…", runtimeVerified: "Génération vérifiée", runtimeTestFailed: "Échec du test de génération", runtimeTestHint: "Envoie une courte requête de test privée au point de terminaison sélectionné. La réponse ne figure pas dans l’historique du chat.",
    saveBeforeRuntimeTest: "Enregistrez les modifications du profil avant de lancer le test de génération.",
    runtimeTestSelectModel: "Sélectionnez un modèle dans cette connexion avant de tester la génération.",
  },
  bn: {
    title: "স্থানীয় মডেল তালিকা", description: "শুধু আপনার নির্বাচিত বা আগে থেকে সেট করা ফোল্ডার পড়ে স্ক্যান করে। ফাইল সরানো, নাম বদলানো বা মুছে ফেলা হয় না।", scan: "মডেল ফাইল স্ক্যান করুন", scanning: "স্ক্যান হচ্ছে…", chooseFolder: "ফোল্ডার নির্বাচন করুন", count: "টি মডেল ফাইল পাওয়া গেছে", empty: "নির্বাচিত ফোল্ডারে সমর্থিত মডেল ফাইল পাওয়া যায়নি।", scanFailed: "নির্বাচিত ফোল্ডার স্ক্যান করা যায়নি। সেগুলো আছে এবং প্রবেশযোগ্য কি না দেখুন।", useForProfile: "সক্রিয় প্রোফাইলে পথ ব্যবহার করুন", noProfile: "ফাইলের পথ ব্যবহার করতে একটি মডেল প্রোফাইল নির্বাচন করুন।", notVerified: "ফাইল পাওয়া মানেই ইঞ্জিন সামঞ্জস্য বা সফল লোড নিশ্চিত নয়। চালুর আগে মডেল মূল্যায়ন করুন।", modified: "পরিবর্তিত", selectedRoots: "স্ক্যান করা ফোল্ডার",
    runtimeTest: "প্রকৃত জেনারেশন যাচাই করুন", runtimeTesting: "জেনারেশন পরীক্ষা হচ্ছে…", runtimeVerified: "জেনারেশন যাচাই হয়েছে", runtimeTestFailed: "জেনারেশন পরীক্ষা ব্যর্থ", runtimeTestHint: "নির্বাচিত endpoint-এ একটি ছোট ব্যক্তিগত পরীক্ষার অনুরোধ পাঠায়। উত্তর চ্যাট ইতিহাসে যোগ হয় না।",
    saveBeforeRuntimeTest: "জেনারেশন পরীক্ষা চালানোর আগে প্রোফাইলের পরিবর্তন সংরক্ষণ করুন।",
    runtimeTestSelectModel: "জেনারেশন পরীক্ষা করার আগে এই সংযোগে একটি মডেল নির্বাচন করুন।",
  },
  pt: {
    title: "Inventário de modelos locais", description: "Analisa em modo somente leitura as pastas selecionadas ou configuradas. Os arquivos nunca são movidos, renomeados ou excluídos.", scan: "Verificar arquivos de modelo", scanning: "Verificando…", chooseFolder: "Escolher pasta", count: "arquivos de modelo encontrados", empty: "Nenhum arquivo de modelo compatível foi encontrado nas pastas selecionadas.", scanFailed: "Não foi possível verificar as pastas. Confira se existem e se estão acessíveis.", useForProfile: "Usar caminho no perfil ativo", noProfile: "Selecione um perfil de modelo para usar um caminho.", notVerified: "Encontrar um arquivo não confirma a compatibilidade do mecanismo nem o carregamento. Avalie o modelo antes de iniciá-lo.", modified: "Modificado", selectedRoots: "Pastas verificadas",
    runtimeTest: "Verificar geração real", runtimeTesting: "Testando geração…", runtimeVerified: "Geração verificada", runtimeTestFailed: "Falha no teste de geração", runtimeTestHint: "Envia uma solicitação de teste curta e privada ao endpoint selecionado. A resposta não é adicionada ao histórico do chat.",
    saveBeforeRuntimeTest: "Salve as alterações do perfil antes de executar o teste de geração.",
    runtimeTestSelectModel: "Selecione um modelo nesta conexão antes de testar a geração.",
  },
  id: {
    title: "Inventaris model lokal", description: "Memindai folder yang Anda pilih atau konfigurasi dalam mode hanya-baca. File tidak pernah dipindahkan, diganti nama, atau dihapus.", scan: "Pindai file model", scanning: "Memindai…", chooseFolder: "Pilih folder", count: "file model ditemukan", empty: "Tidak ditemukan file model yang didukung di folder terpilih.", scanFailed: "Folder terpilih tidak dapat dipindai. Periksa keberadaan dan aksesnya.", useForProfile: "Gunakan jalur pada profil aktif", noProfile: "Pilih profil model untuk menggunakan jalur file.", notVerified: "Penemuan file tidak membuktikan kompatibilitas engine atau keberhasilan pemuatan. Evaluasi model sebelum menjalankannya.", modified: "Diubah", selectedRoots: "Folder yang dipindai",
    runtimeTest: "Verifikasi generasi nyata", runtimeTesting: "Menguji generasi…", runtimeVerified: "Generasi terverifikasi", runtimeTestFailed: "Uji generasi gagal", runtimeTestHint: "Mengirim permintaan uji singkat dan privat ke endpoint terpilih. Respons tidak ditambahkan ke riwayat chat.",
    saveBeforeRuntimeTest: "Simpan perubahan profil sebelum menjalankan uji generasi.",
    runtimeTestSelectModel: "Pilih model pada koneksi ini sebelum menguji generasi.",
  },
  ur: {
    title: "مقامی ماڈلز کی فہرست", description: "صرف آپ کے منتخب کردہ یا پہلے سے ترتیب دیے گئے فولڈرز کو پڑھتا ہے۔ فائلیں منتقل، نام تبدیل یا حذف نہیں کی جاتیں۔", scan: "ماڈل فائلیں اسکین کریں", scanning: "اسکین جاری ہے…", chooseFolder: "فولڈر منتخب کریں", count: "ماڈل فائلیں ملیں", empty: "منتخب فولڈرز میں کوئی معاون ماڈل فائل نہیں ملی۔", scanFailed: "منتخب فولڈرز اسکین نہیں ہو سکے۔ ان کے وجود اور رسائی کی جانچ کریں۔", useForProfile: "فعال پروفائل میں راستہ استعمال کریں", noProfile: "فائل کا راستہ استعمال کرنے کے لیے ماڈل پروفائل منتخب کریں۔", notVerified: "فائل ملنے سے انجن کی مطابقت یا کامیاب لوڈنگ ثابت نہیں ہوتی۔ چلانے سے پہلے ماڈل کا جائزہ لیں۔", modified: "ترمیم شدہ", selectedRoots: "اسکین کیے گئے فولڈرز",
    runtimeTest: "حقیقی جنریشن کی تصدیق کریں", runtimeTesting: "جنریشن کی جانچ جاری ہے…", runtimeVerified: "جنریشن کی تصدیق ہو گئی", runtimeTestFailed: "جنریشن ٹیسٹ ناکام", runtimeTestHint: "منتخب endpoint کو ایک مختصر نجی ٹیسٹ درخواست بھیجتا ہے۔ جواب چیٹ کی تاریخ میں شامل نہیں ہوتا۔",
    saveBeforeRuntimeTest: "جنریشن ٹیسٹ چلانے سے پہلے پروفائل کی تبدیلیاں محفوظ کریں۔",
    runtimeTestSelectModel: "جنریشن ٹیسٹ کرنے سے پہلے اس کنکشن میں ایک ماڈل منتخب کریں۔",
  },
  ru: {
    title: "Локальный каталог моделей", description: "Сканирует только выбранные или ранее настроенные папки в режиме чтения. Файлы не перемещаются, не переименовываются и не удаляются.", scan: "Просканировать модели", scanning: "Сканирование…", chooseFolder: "Выбрать папку", count: "файлов моделей найдено", empty: "В выбранных папках поддерживаемые файлы моделей не найдены.", scanFailed: "Не удалось просканировать выбранные папки. Проверьте их существование и доступ.", useForProfile: "Использовать путь в активном профиле", noProfile: "Выберите профиль модели, чтобы подставить путь к файлу.", notVerified: "Обнаружение файла не подтверждает совместимость движка или успешную загрузку. Перед запуском выполните оценку модели.", modified: "Изменён", selectedRoots: "Просканированные папки",
    runtimeTest: "Проверить реальную генерацию", runtimeTesting: "Проверяем генерацию…", runtimeVerified: "Генерация подтверждена", runtimeTestFailed: "Проверка генерации не пройдена", runtimeTestHint: "Отправляет короткий тестовый запрос выбранному endpoint. Ответ не добавляется в историю чата.",
    saveBeforeRuntimeTest: "Сначала сохраните изменения профиля, затем запускайте проверку генерации.",
    runtimeTestSelectModel: "Перед проверкой генерации выберите модель в этом подключении.",
  },
  de: {
    title: "Lokales Modellverzeichnis", description: "Durchsucht ausgewählte oder bereits konfigurierte Ordner schreibgeschützt. Dateien werden niemals verschoben, umbenannt oder gelöscht.", scan: "Modelldateien durchsuchen", scanning: "Suche läuft…", chooseFolder: "Ordner auswählen", count: "Modelldateien gefunden", empty: "In den ausgewählten Ordnern wurden keine unterstützten Modelldateien gefunden.", scanFailed: "Die ausgewählten Ordner konnten nicht durchsucht werden. Prüfen Sie Existenz und Zugriffsrechte.", useForProfile: "Pfad im aktiven Profil verwenden", noProfile: "Wählen Sie ein Modellprofil, um einen Dateipfad zu übernehmen.", notVerified: "Ein gefundener Dateipfad bestätigt weder Engine-Kompatibilität noch erfolgreiches Laden. Bewerten Sie das Modell vor dem Start.", modified: "Geändert", selectedRoots: "Durchsuchte Ordner",
    runtimeTest: "Echte Generierung prüfen", runtimeTesting: "Generierung wird getestet…", runtimeVerified: "Generierung bestätigt", runtimeTestFailed: "Generierungstest fehlgeschlagen", runtimeTestHint: "Sendet eine kurze private Testanfrage an den ausgewählten Endpunkt. Die Antwort wird nicht zum Chatverlauf hinzugefügt.",
    saveBeforeRuntimeTest: "Speichere die Profiländerungen, bevor du den Generierungstest startest.",
    runtimeTestSelectModel: "Wählen Sie in dieser Verbindung ein Modell aus, bevor Sie die Generierung testen.",
  },
  ja: {
    title: "ローカルモデル一覧", description: "選択済みまたは設定済みのフォルダーを読み取り専用で検索します。ファイルの移動、名前変更、削除は行いません。", scan: "モデルファイルを検索", scanning: "検索中…", chooseFolder: "フォルダーを選択", count: "個のモデルファイルが見つかりました", empty: "選択したフォルダーに対応モデルファイルが見つかりません。", scanFailed: "フォルダーを検索できませんでした。存在とアクセス権を確認してください。", useForProfile: "アクティブプロファイルでパスを使用", noProfile: "ファイルパスを使用するモデルプロファイルを選択してください。", notVerified: "ファイルの検出だけではエンジン互換性や読み込み成功は確認できません。起動前にモデルを評価してください。", modified: "更新日時", selectedRoots: "検索したフォルダー",
    runtimeTest: "実際の生成を確認", runtimeTesting: "生成をテスト中…", runtimeVerified: "生成を確認しました", runtimeTestFailed: "生成テストに失敗しました", runtimeTestHint: "選択したエンドポイントに短い非公開テスト要求を送信します。応答はチャット履歴に追加されません。",
    saveBeforeRuntimeTest: "生成テストを実行する前に、プロファイルの変更を保存してください。",
    runtimeTestSelectModel: "生成をテストする前に、この接続でモデルを選択してください。",
  },
  pcm: {
    title: "Local model list", description: "E dey check only folders wey you choose or don set before, read-only. E no go move, rename or delete your files.", scan: "Scan model files", scanning: "E dey scan…", chooseFolder: "Choose folder", count: "model files found", empty: "No supported model file dey inside the folders wey you choose.", scanFailed: "E no fit scan those folders. Check say dem dey and you get access.", useForProfile: "Use path for active profile", noProfile: "Choose model profile to use this file path.", notVerified: "Finding a file no mean say engine fit use am or say e don load. Check model compatibility before you start am.", modified: "Modified", selectedRoots: "Folders wey dem scan",
    runtimeTest: "Check real generation", runtimeTesting: "We dey test generation…", runtimeVerified: "Generation don confirm", runtimeTestFailed: "Generation test no work", runtimeTestHint: "E send one short private test request go the endpoint wey you choose. E no go add the reply to chat history.",
    saveBeforeRuntimeTest: "Save the profile changes before you run the generation test.",
    runtimeTestSelectModel: "Choose one model for dis connection before you test generation.",
  },
  arz: {
    title: "قائمة الموديلات المحلية", description: "بيفحص المجلدات اللي اخترتها أو ظبطتها قبل كده للقراءة بس. مش بينقل الملفات ولا بيغير اسمها ولا بيمسحها.", scan: "افحص ملفات الموديلات", scanning: "جاري الفحص…", chooseFolder: "اختار مجلد", count: "ملف موديل اتلاقوا", empty: "ملقيناش ملفات موديلات مدعومة في المجلدات المختارة.", scanFailed: "مقدرناش نفحص المجلدات. اتأكد إنها موجودة وإن عندك صلاحية تدخل عليها.", useForProfile: "استخدم المسار في الإعداد النشط", noProfile: "اختار إعداد موديل علشان تستخدم مسار الملف.", notVerified: "العثور على الملف مش دليل إن المحرك متوافق أو إن الموديل اتحمّل بنجاح. قيّم الموديل قبل تشغيله.", modified: "آخر تعديل", selectedRoots: "المجلدات اللي اتفحصت",
    runtimeTest: "اتأكد من التوليد الفعلي", runtimeTesting: "بنجرب التوليد…", runtimeVerified: "التوليد اتأكد بنجاح", runtimeTestFailed: "اختبار التوليد فشل", runtimeTestHint: "بيبعت طلب اختبار قصير وخاص للسيرفر المختار. الرد مش بيتضاف لسجل المحادثة.",
    saveBeforeRuntimeTest: "احفظ تغييرات الإعداد قبل ما تشغّل اختبار التوليد.",
    runtimeTestSelectModel: "اختار موديل في الاتصال ده قبل ما تختبر التوليد.",
  },
};

export function getModelManagerCopy(language: string): ModelManagerCopy {
  return COPY[(Object.prototype.hasOwnProperty.call(COPY, language) ? language : "en") as AppLocale];
}
