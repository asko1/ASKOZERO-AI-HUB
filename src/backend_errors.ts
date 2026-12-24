import { isWorkerEnvelope } from "./worker_protocol";
import type { AppLocale } from "./localization";

/** Stable, versioned error identifiers shared by the Rust bridge and the UI. */
export type BackendErrorCode =
  | "invalid_input"
  | "not_found"
  | "unsupported"
  | "permission_denied"
  | "read_failed"
  | "write_failed"
  | "corrupt_data"
  | "network_unavailable"
  | "timeout"
  | "already_running"
  | "resource_exhausted"
  | "scan_limit_exceeded"
  | "rate_limited"
  | "dependency_missing"
  | "process_failed"
  | "unsafe_path"
  | "unknown";

type ErrorMessages = Record<BackendErrorCode, string>;

const MESSAGES: Record<AppLocale, ErrorMessages> = {
  en: {
    invalid_input: "Some information is invalid. Check the entered values and try again.",
    not_found: "The requested file, model, profile or resource could not be found.",
    unsupported: "This operation or file format is not supported.",
    permission_denied: "Access was denied. Check the file or folder permissions.",
    read_failed: "The data could not be read. Check that the file is accessible and not in use.",
    write_failed: "The data could not be saved. Check available disk space and folder permissions.",
    corrupt_data: "The data appears to be damaged or has an invalid format.",
    network_unavailable: "The service could not be reached. Check the endpoint and network connection.",
    timeout: "The operation took too long and was stopped. Try again.",
    already_running: "This operation is already running. Wait for it to finish before retrying.",
    unsafe_path: 'ASKO PROTECTOR blocked this operation because the selected path is outside the permitted folder or is unsafe.',
    unknown: "An unexpected error occurred. Try again; consult diagnostics if it persists.",
    rate_limited: 'The service is receiving requests too quickly or its usage quota has been reached. Wait and try again.',
    resource_exhausted: 'Available memory or a resource limit was exceeded. Close other apps or use a smaller model.',
    scan_limit_exceeded: 'The selected folders contain too many entries to scan safely. Choose a narrower model folder and try again.',
    dependency_missing: 'A required component or Python package is missing. Install the dependency and try again.',
    process_failed: 'The worker or engine process failed. Check its diagnostics and executable configuration.',
  },
  zh: {
    invalid_input: "部分输入信息无效。请检查填写内容后重试。", not_found: "找不到请求的文件、模型、配置或资源。", unsupported: "不支持此操作或文件格式。", permission_denied: "访问被拒绝。请检查文件或文件夹权限。", read_failed: "无法读取数据。请确认文件可访问且未被占用。", write_failed: "无法保存数据。请检查磁盘空间和文件夹权限。", corrupt_data: "数据可能已损坏或格式无效。", network_unavailable: "无法连接服务。请检查端点和网络连接。", timeout: "操作耗时过长，已停止。请重试。", already_running: "此操作已在运行。请等待完成后再试。", unsafe_path: 'ASKO PROTECTOR 已阻止此操作，因为所选路径不在允许的文件夹内或存在安全风险。',
    unknown: "发生意外错误。请重试；若问题持续，请查看诊断信息。",
    rate_limited: '服务收到的请求过于频繁，或已达到使用配额。请稍后再试。',
    resource_exhausted: '可用内存不足或已达到资源限制。请关闭其他应用或使用更小的模型。',
    scan_limit_exceeded: '所选文件夹中的条目过多，无法安全扫描。请选择范围更小的模型文件夹后重试。',
    dependency_missing: '缺少必需组件或 Python 软件包。请安装依赖后重试。',
    process_failed: '工作进程或引擎进程运行失败。请检查诊断信息和可执行文件配置。',
  },
  hi: {
    invalid_input: "कुछ जानकारी अमान्य है। दर्ज किए गए मान जाँचकर फिर प्रयास करें।", not_found: "माँगी गई फ़ाइल, मॉडल, प्रोफ़ाइल या संसाधन नहीं मिला।", unsupported: "यह कार्रवाई या फ़ाइल फ़ॉर्मैट समर्थित नहीं है।", permission_denied: "पहुँच अस्वीकृत हुई। फ़ाइल या फ़ोल्डर की अनुमतियाँ जाँचें।", read_failed: "डेटा पढ़ा नहीं जा सका। जाँचें कि फ़ाइल उपलब्ध है और उपयोग में नहीं है।", write_failed: "डेटा सहेजा नहीं जा सका। डिस्क स्थान और फ़ोल्डर अनुमतियाँ जाँचें।", corrupt_data: "डेटा क्षतिग्रस्त हो सकता है या उसका फ़ॉर्मैट अमान्य है।", network_unavailable: "सेवा से संपर्क नहीं हो सका। Endpoint और नेटवर्क जाँचें।", timeout: "कार्रवाई में बहुत समय लगा और उसे रोक दिया गया। फिर प्रयास करें।", already_running: "यह कार्रवाई पहले से चल रही है। दोबारा प्रयास करने से पहले प्रतीक्षा करें।", unsafe_path: 'ASKO PROTECTOR ने यह कार्रवाई रोकी क्योंकि चुना गया पथ अनुमत फ़ोल्डर से बाहर है या सुरक्षित नहीं है।',
    unknown: "एक अप्रत्याशित त्रुटि हुई। फिर प्रयास करें; समस्या बनी रहे तो diagnostics देखें।",
    rate_limited: 'सेवा को बहुत अधिक अनुरोध मिल रहे हैं या उपयोग की सीमा पूरी हो गई है। थोड़ी देर बाद फिर प्रयास करें।',
    resource_exhausted: 'उपलब्ध मेमोरी कम है या संसाधन सीमा पूरी हो गई है। अन्य ऐप बंद करें या छोटा मॉडल चुनें।',
    scan_limit_exceeded: 'चुने गए फ़ोल्डरों में सुरक्षित स्कैन के लिए बहुत अधिक प्रविष्टियाँ हैं। मॉडल का छोटा फ़ोल्डर चुनें और फिर प्रयास करें।',
    dependency_missing: 'आवश्यक घटक या Python पैकेज मौजूद नहीं है। निर्भरता स्थापित करके फिर प्रयास करें।',
    process_failed: 'Worker या engine प्रक्रिया विफल हुई। diagnostics और executable सेटिंग जाँचें।',
  },
  es: {
    invalid_input: "Algunos datos no son válidos. Revise los valores e inténtelo de nuevo.", not_found: "No se encontró el archivo, modelo, perfil o recurso solicitado.", unsupported: "Esta operación o formato de archivo no es compatible.", permission_denied: "Acceso denegado. Revise los permisos del archivo o la carpeta.", read_failed: "No se pudieron leer los datos. Compruebe que el archivo esté disponible y no esté en uso.", write_failed: "No se pudieron guardar los datos. Revise el espacio y los permisos de la carpeta.", corrupt_data: "Los datos parecen estar dañados o tienen un formato no válido.", network_unavailable: "No se pudo acceder al servicio. Revise el endpoint y la conexión.", timeout: "La operación tardó demasiado y se detuvo. Inténtelo de nuevo.", already_running: "Esta operación ya está en curso. Espere a que termine antes de repetirla.", unsafe_path: 'ASKO PROTECTOR bloqueó esta operación porque la ruta seleccionada está fuera de la carpeta permitida o no es segura.',
    unknown: "Se produjo un error inesperado. Inténtelo de nuevo; consulte el diagnóstico si persiste.",
    rate_limited: 'El servicio está recibiendo demasiadas solicitudes o se ha alcanzado la cuota de uso. Espere e inténtelo de nuevo.',
    resource_exhausted: 'La memoria disponible es insuficiente o se alcanzó un límite de recursos. Cierre otras aplicaciones o use un modelo más pequeño.',
    scan_limit_exceeded: 'Las carpetas seleccionadas contienen demasiados elementos para analizarlos de forma segura. Elija una carpeta de modelos más específica e inténtelo de nuevo.',
    dependency_missing: 'Falta un componente o paquete de Python necesario. Instale la dependencia e inténtelo de nuevo.',
    process_failed: 'El proceso del worker o del motor falló. Revise el diagnóstico y la configuración del ejecutable.',
  },
  ar: {
    invalid_input: "بعض المعلومات غير صالحة. راجع القيم المدخلة وحاول مرة أخرى.", not_found: "تعذر العثور على الملف أو النموذج أو الملف الشخصي أو المورد المطلوب.", unsupported: "هذه العملية أو صيغة الملف غير مدعومة.", permission_denied: "تم رفض الوصول. تحقق من أذونات الملف أو المجلد.", read_failed: "تعذرت قراءة البيانات. تحقق من إمكانية الوصول إلى الملف وعدم استخدامه.", write_failed: "تعذر حفظ البيانات. تحقق من مساحة القرص وأذونات المجلد.", corrupt_data: "يبدو أن البيانات تالفة أو أن تنسيقها غير صالح.", network_unavailable: "تعذر الوصول إلى الخدمة. تحقق من نقطة الاتصال والشبكة.", timeout: "استغرقت العملية وقتاً طويلاً وتم إيقافها. حاول مرة أخرى.", already_running: "هذه العملية قيد التشغيل بالفعل. انتظر حتى تنتهي قبل إعادة المحاولة.", unsafe_path: 'أوقف ASKO PROTECTOR هذه العملية لأن المسار المحدد خارج المجلد المسموح به أو غير آمن.',
    unknown: "حدث خطأ غير متوقع. حاول مرة أخرى وراجع التشخيص إذا استمرت المشكلة.",
    rate_limited: 'تتلقى الخدمة طلبات كثيرة بسرعة أو تم بلوغ حصة الاستخدام. انتظر قليلاً ثم حاول مرة أخرى.',
    resource_exhausted: 'الذاكرة المتاحة غير كافية أو تم بلوغ حد الموارد. أغلق التطبيقات الأخرى أو استخدم نموذجاً أصغر.',
    scan_limit_exceeded: 'تحتوي المجلدات المحددة على عدد كبير جدًا من العناصر لإجراء فحص آمن. اختر مجلد نموذج أضيق نطاقًا ثم حاول مرة أخرى.',
    dependency_missing: 'هناك مكوّن أو حزمة Python مطلوبة غير موجودة. ثبّت الاعتماد ثم حاول مرة أخرى.',
    process_failed: 'فشلت عملية العامل أو المحرك. راجع معلومات التشخيص وإعداد الملف التنفيذي.',
  },
  fr: {
    invalid_input: "Certaines informations sont invalides. Vérifiez les valeurs saisies et réessayez.", not_found: "Le fichier, modèle, profil ou élément demandé est introuvable.", unsupported: "Cette opération ou ce format de fichier n’est pas pris en charge.", permission_denied: "Accès refusé. Vérifiez les autorisations du fichier ou du dossier.", read_failed: "Impossible de lire les données. Vérifiez que le fichier est accessible et non utilisé.", write_failed: "Impossible d’enregistrer les données. Vérifiez l’espace disque et les droits du dossier.", corrupt_data: "Les données semblent endommagées ou leur format est invalide.", network_unavailable: "Le service est inaccessible. Vérifiez le point de terminaison et le réseau.", timeout: "L’opération a pris trop de temps et a été arrêtée. Réessayez.", already_running: "Cette opération est déjà en cours. Attendez qu’elle se termine avant de réessayer.", unsafe_path: 'ASKO PROTECTOR a bloqué cette opération, car le chemin choisi est hors du dossier autorisé ou n’est pas sûr.',
    unknown: "Une erreur inattendue s’est produite. Réessayez et consultez les diagnostics si elle persiste.",
    rate_limited: 'Le service reçoit trop de requêtes ou le quota d’utilisation est atteint. Attendez puis réessayez.',
    resource_exhausted: 'La mémoire disponible est insuffisante ou une limite de ressources a été atteinte. Fermez d’autres applications ou utilisez un modèle plus petit.',
    scan_limit_exceeded: 'Les dossiers sélectionnés contiennent trop d’éléments pour être analysés en toute sécurité. Choisissez un dossier de modèles plus précis et réessayez.',
    dependency_missing: 'Un composant ou paquet Python requis est manquant. Installez la dépendance puis réessayez.',
    process_failed: 'Le processus du worker ou du moteur a échoué. Vérifiez les diagnostics et la configuration de l’exécutable.',
  },
  bn: {
    invalid_input: "কিছু তথ্য সঠিক নয়। দেওয়া মান পরীক্ষা করে আবার চেষ্টা করুন।", not_found: "অনুরোধ করা ফাইল, মডেল, প্রোফাইল বা সংস্থান পাওয়া যায়নি।", unsupported: "এই কাজ বা ফাইলের ধরন সমর্থিত নয়।", permission_denied: "প্রবেশের অনুমতি নেই। ফাইল বা ফোল্ডারের অনুমতি পরীক্ষা করুন।", read_failed: "তথ্য পড়া যায়নি। ফাইলটি ব্যবহারযোগ্য এবং অন্য কাজে ব্যস্ত নয় কি না দেখুন।", write_failed: "তথ্য সংরক্ষণ করা যায়নি। ডিস্কের জায়গা ও ফোল্ডারের অনুমতি পরীক্ষা করুন।", corrupt_data: "তথ্য ক্ষতিগ্রস্ত বা ভুল ফরম্যাটের হতে পারে।", network_unavailable: "সেবায় সংযোগ করা যায়নি। Endpoint ও নেটওয়ার্ক পরীক্ষা করুন।", timeout: "কাজটি বেশি সময় নিয়েছে এবং থামানো হয়েছে। আবার চেষ্টা করুন।", already_running: "এই কাজটি ইতিমধ্যে চলছে। আবার করার আগে শেষ হওয়া পর্যন্ত অপেক্ষা করুন।", unsafe_path: 'ASKO PROTECTOR এই কাজটি থামিয়েছে, কারণ নির্বাচিত পথটি অনুমোদিত ফোল্ডারের বাইরে বা নিরাপদ নয়।',
    unknown: "অপ্রত্যাশিত ত্রুটি হয়েছে। আবার চেষ্টা করুন; সমস্যা থাকলে diagnostics দেখুন।",
    rate_limited: 'সেবাটিতে খুব ঘন ঘন অনুরোধ পাঠানো হচ্ছে অথবা ব্যবহারের কোটা পূর্ণ হয়েছে। কিছুক্ষণ অপেক্ষা করে আবার চেষ্টা করুন।',
    resource_exhausted: 'উপলব্ধ মেমরি কম বা সম্পদের সীমা পূর্ণ হয়েছে। অন্য অ্যাপ বন্ধ করুন অথবা ছোট মডেল ব্যবহার করুন।',
    scan_limit_exceeded: 'নিরাপদে স্ক্যান করার জন্য নির্বাচিত ফোল্ডারগুলোতে অনেক বেশি আইটেম রয়েছে। মডেলের আরও নির্দিষ্ট ফোল্ডার বেছে নিয়ে আবার চেষ্টা করুন।',
    dependency_missing: 'প্রয়োজনীয় উপাদান বা Python প্যাকেজ নেই। নির্ভরতা ইনস্টল করে আবার চেষ্টা করুন।',
    process_failed: 'Worker বা engine প্রক্রিয়া ব্যর্থ হয়েছে। ডায়াগনস্টিক ও executable সেটিং পরীক্ষা করুন।',
  },
  pt: {
    invalid_input: "Algumas informações são inválidas. Confira os valores e tente novamente.", not_found: "O arquivo, modelo, perfil ou recurso solicitado não foi encontrado.", unsupported: "Esta operação ou formato de arquivo não é compatível.", permission_denied: "Acesso negado. Verifique as permissões do arquivo ou da pasta.", read_failed: "Não foi possível ler os dados. Verifique se o arquivo está acessível e não está em uso.", write_failed: "Não foi possível salvar os dados. Verifique o espaço em disco e as permissões da pasta.", corrupt_data: "Os dados parecem estar danificados ou têm um formato inválido.", network_unavailable: "Não foi possível acessar o serviço. Verifique o endpoint e a conexão.", timeout: "A operação demorou demais e foi interrompida. Tente novamente.", already_running: "Esta operação já está em andamento. Aguarde a conclusão antes de tentar novamente.", unsafe_path: 'O ASKO PROTECTOR bloqueou esta operação porque o caminho escolhido está fora da pasta permitida ou não é seguro.',
    unknown: "Ocorreu um erro inesperado. Tente novamente; consulte os diagnósticos se persistir.",
    rate_limited: 'O serviço está recebendo solicitações em excesso ou a cota de uso foi atingida. Aguarde e tente novamente.',
    resource_exhausted: 'A memória disponível é insuficiente ou um limite de recursos foi atingido. Feche outros aplicativos ou use um modelo menor.',
    scan_limit_exceeded: 'As pastas selecionadas contêm itens demais para uma verificação segura. Escolha uma pasta de modelos mais específica e tente novamente.',
    dependency_missing: 'Está faltando um componente ou pacote Python necessário. Instale a dependência e tente novamente.',
    process_failed: 'O processo do worker ou do mecanismo falhou. Verifique os diagnósticos e a configuração do executável.',
  },
  id: {
    invalid_input: "Beberapa informasi tidak valid. Periksa nilai yang dimasukkan lalu coba lagi.", not_found: "File, model, profil, atau sumber daya yang diminta tidak ditemukan.", unsupported: "Operasi atau format file ini tidak didukung.", permission_denied: "Akses ditolak. Periksa izin file atau folder.", read_failed: "Data tidak dapat dibaca. Pastikan file dapat diakses dan tidak sedang digunakan.", write_failed: "Data tidak dapat disimpan. Periksa ruang disk dan izin folder.", corrupt_data: "Data tampaknya rusak atau memiliki format yang tidak valid.", network_unavailable: "Layanan tidak dapat dijangkau. Periksa endpoint dan koneksi jaringan.", timeout: "Operasi terlalu lama dan dihentikan. Silakan coba lagi.", already_running: "Operasi ini sedang berjalan. Tunggu hingga selesai sebelum mencoba lagi.", unsafe_path: 'ASKO PROTECTOR memblokir tindakan ini karena jalur yang dipilih berada di luar folder yang diizinkan atau tidak aman.',
    unknown: "Terjadi kesalahan tak terduga. Coba lagi; periksa diagnostik jika masalah berlanjut.",
    rate_limited: 'Layanan menerima terlalu banyak permintaan atau kuota penggunaan telah tercapai. Tunggu sebentar lalu coba lagi.',
    resource_exhausted: 'Memori yang tersedia tidak cukup atau batas sumber daya telah tercapai. Tutup aplikasi lain atau gunakan model yang lebih kecil.',
    scan_limit_exceeded: 'Folder yang dipilih berisi terlalu banyak item untuk dipindai dengan aman. Pilih folder model yang lebih spesifik lalu coba lagi.',
    dependency_missing: 'Komponen atau paket Python yang diperlukan tidak tersedia. Pasang dependensi lalu coba lagi.',
    process_failed: 'Proses worker atau mesin gagal. Periksa diagnostik dan konfigurasi executable.',
  },
  ur: {
    invalid_input: "کچھ معلومات درست نہیں ہیں۔ درج کردہ اقدار دیکھ کر دوبارہ کوشش کریں۔", not_found: "درخواست کردہ فائل، ماڈل، پروفائل یا وسیلہ نہیں ملا۔", unsupported: "یہ عمل یا فائل فارمیٹ معاون نہیں ہے۔", permission_denied: "رسائی مسترد ہوئی۔ فائل یا فولڈر کی اجازتیں دیکھیں۔", read_failed: "ڈیٹا نہیں پڑھا جا سکا۔ دیکھیں کہ فائل دستیاب ہے اور استعمال میں نہیں۔", write_failed: "ڈیٹا محفوظ نہیں ہو سکا۔ ڈسک کی جگہ اور فولڈر کی اجازتیں دیکھیں۔", corrupt_data: "ڈیٹا خراب یا غلط فارمیٹ میں معلوم ہوتا ہے۔", network_unavailable: "سروس تک رسائی نہیں ہو سکی۔ Endpoint اور نیٹ ورک دیکھیں۔", timeout: "عمل میں بہت وقت لگا اور اسے روک دیا گیا۔ دوبارہ کوشش کریں۔", already_running: "یہ عمل پہلے سے جاری ہے۔ دوبارہ کوشش سے پہلے اس کے ختم ہونے کا انتظار کریں۔", unsafe_path: 'ASKO PROTECTOR نے یہ عمل روک دیا کیونکہ منتخب کردہ راستہ مجاز فولڈر سے باہر ہے یا محفوظ نہیں ہے۔',
    unknown: "غیر متوقع خرابی پیش آئی۔ دوبارہ کوشش کریں؛ مسئلہ برقرار ہو تو تشخیصی معلومات دیکھیں۔",
    rate_limited: 'سروس کو بہت زیادہ درخواستیں موصول ہو رہی ہیں یا استعمال کی حد پوری ہو گئی ہے۔ کچھ دیر انتظار کرکے دوبارہ کوشش کریں۔',
    resource_exhausted: 'دستیاب میموری ناکافی ہے یا وسائل کی حد پوری ہو گئی ہے۔ دوسری ایپس بند کریں یا چھوٹا ماڈل استعمال کریں۔',
    scan_limit_exceeded: 'منتخب کردہ فولڈرز میں محفوظ اسکین کے لیے بہت زیادہ اندراجات ہیں۔ ماڈل کا زیادہ محدود فولڈر منتخب کرکے دوبارہ کوشش کریں۔',
    dependency_missing: 'ضروری جزو یا Python پیکیج موجود نہیں۔ انحصار انسٹال کرکے دوبارہ کوشش کریں۔',
    process_failed: 'Worker یا engine کا عمل ناکام ہوا۔ تشخیصی معلومات اور executable کی ترتیب دیکھیں۔',
  },
  ru: {
    invalid_input: "Некоторые данные заполнены неверно. Проверьте значения и повторите попытку.",
    not_found: "Не удалось найти запрошенный файл, модель, профиль или ресурс.",
    unsupported: "Эта операция или формат файла не поддерживаются.",
    permission_denied: "Доступ запрещён. Проверьте разрешения для файла или папки.",
    read_failed: "Не удалось прочитать данные. Проверьте доступность файла и не используется ли он другой программой.",
    write_failed: "Не удалось сохранить данные. Проверьте свободное место и права доступа к папке.",
    corrupt_data: "Данные повреждены или имеют некорректный формат.",
    network_unavailable: "Не удалось подключиться к сервису. Проверьте адрес конечной точки и сетевое соединение.",
    timeout: "Операция выполнялась слишком долго и была остановлена. Попробуйте ещё раз.",
    already_running: "Эта операция уже выполняется. Дождитесь её завершения и повторите попытку.",
    unsafe_path: 'ASKO PROTECTOR остановил операцию: выбранный путь находится вне разрешённой папки или небезопасен.',
    unknown: "Произошла непредвиденная ошибка. Повторите попытку; если проблема сохранится, проверьте диагностику.",
    rate_limited: 'Сервис получил слишком много запросов или достигнута квота использования. Подождите и повторите попытку.',
    resource_exhausted: 'Недостаточно доступной памяти или достигнут лимит ресурсов. Закройте другие программы либо выберите более лёгкую модель.',
    scan_limit_exceeded: 'В выбранных папках слишком много объектов для безопасного сканирования. Выберите более узкую папку с моделями и повторите попытку.',
    dependency_missing: 'Не найден необходимый компонент или пакет Python. Установите недостающую зависимость и повторите попытку.',
    process_failed: 'Рабочий процесс или вычислительный модуль завершился с ошибкой. Проверьте журнал диагностики и настройки запуска.',
  },
  de: {
    invalid_input: "Einige Angaben sind ungültig. Prüfe die Eingaben und versuche es erneut.", not_found: "Die angeforderte Datei, das Modell, Profil oder die Ressource wurde nicht gefunden.", unsupported: "Dieser Vorgang oder dieses Dateiformat wird nicht unterstützt.", permission_denied: "Zugriff verweigert. Prüfe die Datei- oder Ordnerberechtigungen.", read_failed: "Die Daten konnten nicht gelesen werden. Prüfe, ob die Datei zugänglich und nicht in Benutzung ist.", write_failed: "Die Daten konnten nicht gespeichert werden. Prüfe Speicherplatz und Ordnerberechtigungen.", corrupt_data: "Die Daten sind möglicherweise beschädigt oder falsch formatiert.", network_unavailable: "Der Dienst ist nicht erreichbar. Prüfe Endpunkt und Netzwerkverbindung.", timeout: "Der Vorgang dauerte zu lange und wurde abgebrochen. Versuche es erneut.", already_running: "Dieser Vorgang läuft bereits. Warte vor einem erneuten Versuch auf den Abschluss.", unsafe_path: 'ASKO PROTECTOR hat diesen Vorgang blockiert, weil der gewählte Pfad außerhalb des erlaubten Ordners liegt oder unsicher ist.',
    unknown: "Ein unerwarteter Fehler ist aufgetreten. Versuche es erneut und prüfe bei Bedarf die Diagnose.",
    rate_limited: 'Der Dienst erhält zu viele Anfragen oder das Nutzungskontingent ist ausgeschöpft. Warte kurz und versuche es erneut.',
    resource_exhausted: 'Der verfügbare Speicher reicht nicht aus oder ein Ressourcenlimit wurde erreicht. Schließe andere Apps oder verwende ein kleineres Modell.',
    scan_limit_exceeded: 'Die ausgewählten Ordner enthalten zu viele Einträge für eine sichere Suche. Wähle einen engeren Modellordner und versuche es erneut.',
    dependency_missing: 'Eine erforderliche Komponente oder ein Python-Paket fehlt. Installiere die Abhängigkeit und versuche es erneut.',
    process_failed: 'Der Worker- oder Engine-Prozess ist fehlgeschlagen. Prüfe Diagnose und Konfiguration der ausführbaren Datei.',
  },
  ja: {
    invalid_input: "入力内容に誤りがあります。値を確認してもう一度お試しください。", not_found: "指定されたファイル、モデル、プロファイル、またはリソースが見つかりません。", unsupported: "この操作またはファイル形式はサポートされていません。", permission_denied: "アクセスが拒否されました。ファイルまたはフォルダーの権限を確認してください。", read_failed: "データを読み取れません。ファイルにアクセスでき、使用中でないことを確認してください。", write_failed: "データを保存できません。空き容量とフォルダーの権限を確認してください。", corrupt_data: "データが破損しているか、形式が正しくない可能性があります。", network_unavailable: "サービスに接続できません。エンドポイントとネットワークを確認してください。", timeout: "処理に時間がかかりすぎたため停止しました。もう一度お試しください。", already_running: "この処理はすでに実行中です。完了してから再試行してください。", unsafe_path: '選択したパスが許可されたフォルダーの外にあるか安全でないため、ASKO PROTECTOR がこの操作を停止しました。',
    unknown: "予期しないエラーが発生しました。再試行し、続く場合は診断情報を確認してください。",
    rate_limited: 'サービスへのリクエストが多すぎるか、利用上限に達しました。しばらく待ってから再試行してください。',
    resource_exhausted: '使用可能なメモリが不足しているか、リソース上限に達しました。他のアプリを閉じるか、小さいモデルを使用してください。',
    scan_limit_exceeded: '選択したフォルダー内の項目が多すぎるため、安全にスキャンできません。対象を絞ったモデルフォルダーを選択して再試行してください。',
    dependency_missing: '必要なコンポーネントまたは Python パッケージがありません。依存関係をインストールして再試行してください。',
    process_failed: 'Worker またはエンジンのプロセスが失敗しました。診断情報と実行ファイルの設定を確認してください。',
  },
  pcm: {
    invalid_input: "Some information no correct. Check wetin you enter and try again.", not_found: "We no fit find the file, model, profile or resource wey you request.", unsupported: "This action or file format no dey supported.", permission_denied: "Access no gree. Check permission for the file or folder.", read_failed: "We no fit read the data. Check say the file dey available and no other app dey use am.", write_failed: "We no fit save the data. Check free disk space and folder permission.", corrupt_data: "The data fit don spoil or the format no correct.", network_unavailable: "We no fit reach the service. Check the endpoint and network connection.", timeout: "The action take too long, so we stop am. Try again.", already_running: "This action don already start. Wait make e finish before you try again.", unsafe_path: 'ASKO PROTECTOR stop this action because di path wey you choose no dey inside di allowed folder or e no safe.',
    unknown: "Something unexpected happen. Try again; check diagnostics if e continue.",
    rate_limited: 'Di service dey receive too many requests or di usage quota don finish. Wait small and try again.',
    resource_exhausted: 'Memory wey dey available no reach or resource limit don full. Close other apps or use smaller model.',
    scan_limit_exceeded: 'Di folders wey you select get too many items to scan am safely. Choose one smaller model folder and try again.',
    dependency_missing: 'One component or Python package wey you need no dey. Install the dependency and try again.',
    process_failed: 'The worker or engine process no work. Check diagnostics and executable settings.',
  },
  arz: {
    invalid_input: "فيه بيانات مش مظبوطة. راجع القيم اللي دخلتها وجرب تاني.", not_found: "مش قادرين نلاقي الملف أو الموديل أو البروفايل أو المورد المطلوب.", unsupported: "العملية دي أو صيغة الملف دي مش مدعومة.", permission_denied: "الوصول مرفوض. راجع صلاحيات الملف أو المجلد.", read_failed: "مش قادرين نقرا البيانات. اتأكد إن الملف متاح ومش مفتوح في برنامج تاني.", write_failed: "مش قادرين نحفظ البيانات. راجع المساحة الفاضية وصلاحيات المجلد.", corrupt_data: "البيانات شكلها تالفة أو تنسيقها مش صحيح.", network_unavailable: "مش قادرين نوصل للخدمة. راجع عنوان endpoint واتصال الإنترنت.", timeout: "العملية أخدت وقت أطول من اللازم واتوقفت. جرب تاني.", already_running: "العملية دي شغالة بالفعل. استنى لما تخلص قبل ما تعيد المحاولة.", unsafe_path: 'ASKO PROTECTOR وقف العملية دي علشان المسار اللي اخترته برّه المجلد المسموح أو مش آمن.',
    unknown: "حصل خطأ غير متوقع. جرب تاني، وراجع التشخيص لو المشكلة استمرت.",
    rate_limited: 'الخدمة وصلها طلبات كتير بسرعة أو حصة الاستخدام خلصت. استنى شوية وجرب تاني.',
    resource_exhausted: 'الذاكرة المتاحة مش كفاية أو وصلنا لحد الموارد. اقفل برامج تانية أو استخدم موديل أصغر.',
    scan_limit_exceeded: 'الفولدرات اللي اخترتها فيها عناصر كتير قوي علشان نعمل فحص آمن. اختار فولدر موديلات أضيق وجرب تاني.',
    dependency_missing: 'فيه مكوّن أو حزمة Python مطلوبة مش موجودة. ثبّت الاعتماد وجرب تاني.',
    process_failed: 'عملية الـ worker أو المحرك فشلت. راجع التشخيص وإعدادات الملف التنفيذي.',
  },
};

const CODE_SET = new Set<BackendErrorCode>([
  "invalid_input", "not_found", "unsupported", "permission_denied", "read_failed",
  "write_failed", "corrupt_data", "network_unavailable", "timeout", "already_running",
  "resource_exhausted", "scan_limit_exceeded", "rate_limited", "dependency_missing", "process_failed", "unsafe_path", "unknown",
]);

function errorText(error: unknown): string {
  if (typeof error === "string") return error;
  if (error instanceof Error) return error.message;
  if (error && typeof error === "object" && "message" in error) return String((error as { message: unknown }).message);
  return "";
}

function codeFromEnvelope(raw: string): BackendErrorCode | null {
  const marker = "ASKOZERO_ERROR:";
  const markerIndex = raw.indexOf(marker);
  if (markerIndex < 0) return null;
  try {
    const value: unknown = JSON.parse(raw.slice(markerIndex + marker.length));
    if (!value || typeof value !== "object") return null;
    const envelope = value as { namespace?: unknown; version?: unknown; code?: unknown };
    if (envelope.namespace !== "askozero.command-error" || envelope.version !== 1 || typeof envelope.code !== "string") return null;
    return CODE_SET.has(envelope.code as BackendErrorCode) ? envelope.code as BackendErrorCode : null;
  } catch {
    return null;
  }
}

function legacyCode(raw: string): BackendErrorCode {
  const value = raw.toLocaleLowerCase();
  if (/asko\s+protector/.test(value)) return "unsafe_path";
  if (/already running|already in progress|уже выполняется|уже запущен/.test(value)) return "already_running";
  if (/http\s*(401|403)|status\s*(401|403)|unauthorized|forbidden|не задана переменная среды с api-ключом|переменная среды.*пуста/.test(value)) return "permission_denied";
  if (/http\s*404|status\s*404|not found|could not find|could not be found|unable to locate|does not exist|no such file|не удалось найти|не удается найти|не удаётся найти|не удалось обнаружить|не найден|не существует|не обнаружен/.test(value)) return "not_found";
  if (/http\s*429|status\s*429|rate limit|quota exceeded|лимит запросов|превышена квота/.test(value)) return "rate_limited";
  if (/http\s*(408|504)|status\s*(408|504)|gateway timeout/.test(value)) return "timeout";
  if (/http\s*(502|503)|status\s*(502|503)|bad gateway|service unavailable/.test(value)) return "network_unavailable";
  if (/out of memory|outofdevicememory|out of video memory|insufficient vram|not enough vram|resource exhausted|недостаточно доступной памяти|недостаточно видеопамяти|нехватк.*памяти|не хватает видеопамяти|недостаточно видеопамяти|мало видеопамяти/.test(value)) return "resource_exhausted";
  if (/modulenotfounderror|no module named|importerror|не установлена библиотека|missing dependency|не найден необходимый компонент|отсутствует необходимый компонент|отсутствует пакет python|не найден пакет python|пакет.*отсутств/.test(value)) return "dependency_missing";
  if (/worker.*failed|process failed|процесс.*завершился с ошибкой|не удалось запустить.*worker|generation failed|ошибка генерации|генерация не подтверждена|модель не вернул|вернул пустой ответ|вернул http|ошибка запуска|проверка endpoint/.test(value)) return "process_failed";
  if (/timed? out|timeout|за \d+ секунд|время ожидания|превышено время/.test(value)) return "timeout";
  if (/permission denied|access is denied|отказано в доступе|нет разрешения|доступ запрещён|доступ запрещен/.test(value)) return "permission_denied";
  if (/connection refused|failed to connect|network is unreachable|не удалось подключиться|не удалось связаться|сетевая ошибка|endpoint недоступ|dns lookup failed/.test(value)) return "network_unavailable";
  if (/corrupt|поврежд|некорректн.*формат|invalid json|не соответствует json/.test(value)) return "corrupt_data";
  if (/unsupported|не поддерживается|не поддерживаем|формат файла не поддерж/.test(value)) return "unsupported";
  if (/multiple model|ambiguous model|incomplete shard|missing shard|набор файлов модели неполный|смешаны части модели|части разных моделей|несколько отдельных каталогах|несколько отдельных файлов моделей|слишком много файлов весов|слишком много файлов для безопасной проверки|папка слишком велика для безопасной проверки|укажите файл модели или папку одного набора весов/.test(value)) return "invalid_input";
  if (/file not found|resource not found|не найден файл|файл не существует|ресурс не найден/.test(value)) return "not_found";
  if (/не удалось прочитать|failed to read|cannot read|could not read/.test(value)) return "read_failed";
  if (/не удалось записать|не удалось сохранить|failed to write|failed to save|cannot write/.test(value)) return "write_failed";
  if (/invalid|неверн|недопустим|неправильн/.test(value)) return "invalid_input";
  return "unknown";
}

/** Localize a previously validated stable error code without exposing diagnostics. */
export function getBackendErrorMessageForCode(code: string | null | undefined, language: string): string {
  const locale = Object.prototype.hasOwnProperty.call(MESSAGES, language) ? language as AppLocale : "en";
  const normalized = typeof code === "string" && CODE_SET.has(code as BackendErrorCode)
    ? code as BackendErrorCode
    : "unknown";
  return MESSAGES[locale][normalized];
}

/** Validate and localize a versioned worker or native task diagnostic event. */
export function getTaskEventErrorMessage(event: unknown, language: string): string | null {
  if (!event || typeof event !== "object") return null;
  const value = event as { errorNamespace?: unknown; errorVersion?: unknown; errorCode?: unknown };
  const isWorkerError = value.errorNamespace === "askozero.worker-error";
  const isJournalError = value.errorNamespace === "askozero.journal-error";
  if ((!isWorkerError && !isJournalError) || value.errorVersion !== 1 || typeof value.errorCode !== "string") return null;
  if (isWorkerError && !isWorkerEnvelope(event)) return null;
  return getBackendErrorMessageForCode(value.errorCode, language);
}

/** Validate the narrower Python-worker event contract. */
export function getWorkerEventErrorMessage(event: unknown, language: string): string | null {
  if (!event || typeof event !== "object") return null;
  const value = event as { errorNamespace?: unknown; errorVersion?: unknown; errorCode?: unknown };
  if (value.errorNamespace !== "askozero.worker-error" || value.errorVersion !== 1 || typeof value.errorCode !== "string") return null;
  return getTaskEventErrorMessage(event, language);
}

/** Convert native command failures to safe, consistently localized UI text. */
export function getBackendErrorMessage(error: unknown, language: string): string {
  const locale = Object.prototype.hasOwnProperty.call(MESSAGES, language) ? language as AppLocale : "en";
  const raw = errorText(error);
  const code = codeFromEnvelope(raw) ?? legacyCode(raw);
  return MESSAGES[locale][code];
}

/**
 * Return a bounded, credential-redacted technical detail for an action-level
 * error. Stable error codes remain the user-facing headline; this detail avoids
 * turning every unknown failure into an unhelpful generic toast.
 */
export function getBackendErrorDetail(error: unknown): string {
  const raw = errorText(error).trim();
  if (!raw) return "";
  const marker = "ASKOZERO_ERROR:";
  const markerIndex = raw.indexOf(marker);
  if (markerIndex >= 0) {
    try {
      const envelope = JSON.parse(raw.slice(markerIndex + marker.length)) as { detail?: unknown };
      if (typeof envelope.detail === "string") return sanitizeTechnicalDetail(envelope.detail);
    } catch { /* Fall through to the bounded plain-text handler. */ }
    return "";
  }
  return sanitizeTechnicalDetail(raw);
}

function sanitizeTechnicalDetail(value: string): string {
  let safe = value.replace(/https?:\/\/[^\s/@:]+:[^\s/@]+@/gi, "https://[credentials]@");
  safe = safe.replace(/\bBearer\s+[A-Za-z0-9._~+\/-]+=*/gi, "Bearer [REDACTED]");
  safe = safe.replace(/\b(api[_-]?key|access[_-]?token|refresh[_-]?token|id[_-]?token|authorization|password|passwd|secret|cookie|set-cookie|session[_-]?id|private[_-]?key)\b\s*[:=]\s*([^\s,;&}]+)/gi, "$1=[REDACTED]");
  safe = safe.replace(/\s+/g, " ").trim();
  return Array.from(safe).slice(0, 420).join("");
}

function normalizedErrorText(value: string): string {
  return value.toLocaleLowerCase().replace(/[.!?…:;·]+/g, " ").replace(/\s+/g, " ").trim();
}

export function getBackendErrorMessageWithDetail(error: unknown, language: string): string {
  const headline = getBackendErrorMessage(error, language);
  const detail = getBackendErrorDetail(error);
  // Some worker/native boundaries already return the localized headline as
  // their detail. Avoid showing the same generic sentence twice.
  if (!detail || normalizedErrorText(detail) === normalizedErrorText(headline)) return headline;
  return `${headline} · ${detail}`;
}


/** Detect cancellation without coupling the UI to the current display language. */
export function isCancellationError(error: unknown): boolean {
  if (error && typeof error === "object" && "name" in error && (error as { name?: unknown }).name === "AbortError") return true;
  const raw = errorText(error).toLocaleLowerCase();
  return /\b(cancelled|canceled|aborted)\b|запрос отмен[её]н/.test(raw);
}
