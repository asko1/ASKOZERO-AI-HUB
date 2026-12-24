import type { AppLocale } from "./localization";

/** User-facing copy for runtime/task diagnostics, kept separate from raw technical details. */
export type JournalMessageKey =
  | "totalRecords" | "eventHistory" | "activeTasks" | "runningNow" | "warnings" | "errorsAndStops"
  | "filters" | "all" | "training" | "images" | "video" | "network" | "voice" | "errors"
  | "search" | "clear" | "clearing" | "clearTitle" | "clearConfirm" | "clearSuccess" | "clearFailed"
  | "refreshSuccess" | "refreshFailed" | "event" | "type" | "status" | "time" | "task" | "details" | "empty"
  | "runningStatus" | "successStatus" | "warningStatus" | "errorStatus" | "failedStatus" | "cancelledStatus"
  | "imageTask" | "trainingTask" | "networkTask" | "voiceTask" | "videoTask" | "audioTask"
  | "otherTask" | "technicalDetails" | "eventInfoFallback" | "eventWarningFallback" | "eventErrorFallback";

export type JournalCopy = Record<JournalMessageKey, string>;

const LOCALES: readonly AppLocale[] = ["en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur", "ru", "de", "ja", "pcm", "arz"];
type Row = readonly [string, string, string, string, string, string, string, string, string, string, string, string, string, string, string];

const ROWS: Record<JournalMessageKey, Row> = {
  totalRecords: ["Total records", "记录总数", "कुल रिकॉर्ड", "Registros totales", "إجمالي السجلات", "Nombre total d’enregistrements", "মোট রেকর্ড", "Registros totais", "Total catatan", "کل ریکارڈ", "Всего записей", "Gesamteinträge", "総記録数", "Total records", "إجمالي السجلات"],
  eventHistory: ["Event history", "事件历史", "इवेंट इतिहास", "Historial de eventos", "سجل الأحداث", "Historique des événements", "ইভেন্টের ইতিহাস", "Histórico de eventos", "Riwayat peristiwa", "واقعات کی تاریخ", "История событий", "Ereignisverlauf", "イベント履歴", "Event history", "سجل الأحداث"],
  activeTasks: ["Active tasks", "活动任务", "सक्रिय कार्य", "Tareas activas", "المهام النشطة", "Tâches actives", "সক্রিয় কাজ", "Tarefas ativas", "Tugas aktif", "فعال کام", "Активные задачи", "Aktive Aufgaben", "実行中のタスク", "Active tasks", "المهام النشطة"],
  runningNow: ["Running now", "正在运行", "अभी चल रहे हैं", "En ejecución", "قيد التشغيل الآن", "En cours", "এখন চলছে", "Em execução", "Sedang berjalan", "ابھی جاری", "Сейчас выполняются", "Laufen gerade", "現在実行中", "E dey run now", "شغالة دلوقتي"],
  warnings: ["Warnings", "警告", "चेतावनियाँ", "Advertencias", "تحذيرات", "Avertissements", "সতর্কতা", "Avisos", "Peringatan", "انتباہات", "Предупреждения", "Warnungen", "警告", "Warnings", "تحذيرات"],
  errorsAndStops: ["Errors and stops", "错误和停止", "त्रुटियाँ और रुकावटें", "Errores e interrupciones", "الأخطاء والتوقفات", "Erreurs et arrêts", "ত্রুটি ও থেমে যাওয়া", "Erros e interrupções", "Kesalahan dan penghentian", "غلطیاں اور رکاوٹیں", "Ошибки и остановки", "Fehler und Abbrüche", "エラーと停止", "Errors and stops", "أخطاء وتوقفات"],
  filters: ["Journal filters", "日志筛选", "लॉग फ़िल्टर", "Filtros del registro", "عوامل تصفية السجل", "Filtres du journal", "লগ ফিল্টার", "Filtros do registro", "Filter jurnal", "لاگ فلٹرز", "Фильтры журнала", "Protokollfilter", "ログフィルター", "Journal filters", "فلاتر السجل"],
  all: ["All", "全部", "सभी", "Todos", "الكل", "Tout", "সব", "Todos", "Semua", "تمام", "Все", "Alle", "すべて", "All", "الكل"],
  training: ["Training", "训练", "प्रशिक्षण", "Entrenamiento", "التدريب", "Entraînement", "প্রশিক্ষণ", "Treinamento", "Pelatihan", "تربیت", "Обучение", "Training", "学習", "Training", "التدريب"],
  images: ["Images", "图像", "छवियाँ", "Imágenes", "الصور", "Images", "ছবি", "Imagens", "Gambar", "تصاویر", "Изображения", "Bilder", "画像", "Images", "الصور"],
  video: ["Video", "视频", "वीडियो", "Vídeo", "فيديو", "Vidéo", "ভিডিও", "Vídeo", "Video", "ویڈیو", "Видео", "Video", "動画", "Video", "فيديو"],
  network: ["Network & servers", "网络和服务器", "नेटवर्क और सर्वर", "Red y servidores", "الشبكة والخوادم", "Réseau et serveurs", "নেটওয়ার্ক ও সার্ভার", "Rede e servidores", "Jaringan dan server", "نیٹ ورک اور سرور", "Сеть и серверы", "Netzwerk und Server", "ネットワークとサーバー", "Network and servers", "الشبكة والسيرفرات"],
  voice: ["Voice & audio", "语音与音频", "वॉइस और ऑडियो", "Voz y audio", "الصوت والوسائط الصوتية", "Voix et audio", "ভয়েস ও অডিও", "Voz e áudio", "Suara & audio", "آواز اور آڈیو", "Голос и аудио", "Sprache und Audio", "音声とオーディオ", "Voice plus audio", "الصوت والصوتيات"],
  errors: ["Errors", "错误", "त्रुटियाँ", "Errores", "أخطاء", "Erreurs", "ত্রুটি", "Erros", "Kesalahan", "غلطیاں", "Ошибки", "Fehler", "エラー", "Errors", "أخطاء"],
  search: ["Search journal", "搜索日志", "लॉग खोजें", "Buscar en el registro", "ابحث في السجل", "Rechercher dans le journal", "লগ খুঁজুন", "Pesquisar no registro", "Cari jurnal", "لاگ تلاش کریں", "Поиск в журнале", "Protokoll durchsuchen", "ログを検索", "Search journal", "ابحث في السجل"],
  clear: ["Clear journal", "清除日志", "लॉग साफ़ करें", "Borrar registro", "مسح السجل", "Effacer le journal", "লগ মুছুন", "Limpar registro", "Hapus jurnal", "لاگ صاف کریں", "Очистить журнал", "Protokoll leeren", "ログを消去", "Clear journal", "امسح السجل"],
  clearing: ["Clearing…", "正在清除…", "साफ़ किया जा रहा है…", "Borrando…", "جارٍ المسح…", "Effacement…", "মুছে ফেলা হচ্ছে…", "Limpando…", "Menghapus…", "صاف ہو رہا ہے…", "Очищаем…", "Wird geleert…", "消去中…", "E dey clear…", "جاري المسح…"],
  clearTitle: ["Clear process journal", "清除进程日志", "प्रोसेस लॉग साफ़ करें", "Borrar el registro de procesos", "مسح سجل العمليات", "Effacer le journal des processus", "প্রসেস লগ মুছুন", "Limpar registro de processos", "Hapus jurnal proses", "پروسیس لاگ صاف کریں", "Очистить журнал процессов", "Prozessprotokoll leeren", "プロセスログを消去", "Clear process journal", "امسح سجل العمليات"],
  clearConfirm: ["Delete all process journal entries and their archives? Chat history, model-server logs and task files are not affected. New events will continue to be recorded.", "删除所有进程日志记录及其存档？聊天记录、模型服务器日志和任务文件不会受到影响。新事件仍会继续记录。", "क्या सभी प्रोसेस लॉग और उनके आर्काइव हटाएँ? चैट इतिहास, मॉडल सर्वर लॉग और टास्क फ़ाइलें प्रभावित नहीं होंगी। नए इवेंट रिकॉर्ड होते रहेंगे।", "¿Eliminar todas las entradas y archivos del registro de procesos? El historial de chat, los registros del servidor de modelos y los archivos de tareas no se verán afectados. Se seguirán registrando eventos nuevos.", "هل تريد حذف كل إدخالات سجل العمليات وأرشيفاتها؟ لن يتأثر سجل الدردشة أو سجلات خوادم النماذج أو ملفات المهام. ستستمر الأحداث الجديدة في التسجيل.", "Supprimer toutes les entrées du journal des processus et leurs archives ? L’historique des discussions, les journaux des serveurs de modèles et les fichiers de tâches ne seront pas affectés. Les nouveaux événements continueront d’être enregistrés.", "সব প্রসেস লগ এন্ট্রি ও আর্কাইভ মুছবেন? চ্যাট ইতিহাস, মডেল-সার্ভার লগ ও টাস্ক ফাইল প্রভাবিত হবে না। নতুন ইভেন্ট রেকর্ড হতে থাকবে।", "Excluir todas as entradas do registro de processos e seus arquivos? O histórico do chat, os logs dos servidores de modelos e os arquivos de tarefas não serão afetados. Novos eventos continuarão sendo registrados.", "Hapus semua entri jurnal proses beserta arsipnya? Riwayat chat, log server model, dan file tugas tidak terpengaruh. Peristiwa baru tetap akan dicatat.", "کیا تمام پروسیس لاگ اندراجات اور آرکائیوز حذف کریں؟ چیٹ ہسٹری، ماڈل سرور لاگز اور ٹاسک فائلیں متاثر نہیں ہوں گی۔ نئے واقعات ریکارڈ ہوتے رہیں گے۔", "Удалить все записи журнала процессов и архивы? История чатов, журналы серверов моделей и файлы задач не затрагиваются. Новые события продолжат записываться.", "Alle Prozessprotokolleinträge und Archive löschen? Chatverlauf, Modellserver-Protokolle und Aufgabendateien bleiben unberührt. Neue Ereignisse werden weiterhin aufgezeichnet.", "すべてのプロセスログとアーカイブを削除しますか？チャット履歴、モデルサーバーログ、タスクファイルには影響しません。新しいイベントの記録は続きます。", "Delete all process journal entries and archives? Chat history, model-server logs and task files no go change. New events go continue to record.", "تمسح كل سجلات العمليات وأرشيفاتها؟ سجل الشات وسجلات سيرفرات الموديلات وملفات المهام مش هتتأثر. الأحداث الجديدة هتفضل تتسجل."],
  clearSuccess: ["Process journal cleared. Files removed: {count}.", "进程日志已清除。删除文件：{count}。", "प्रोसेस लॉग साफ़ हुआ। हटाई गई फ़ाइलें: {count}।", "Registro de procesos borrado. Archivos eliminados: {count}.", "تم مسح سجل العمليات. الملفات المحذوفة: {count}.", "Journal des processus effacé. Fichiers supprimés : {count}.", "প্রসেস লগ মুছে ফেলা হয়েছে। মুছে ফেলা ফাইল: {count}।", "Registro de processos limpo. Arquivos removidos: {count}.", "Jurnal proses dihapus. File yang dihapus: {count}.", "پروسیس لاگ صاف ہو گیا۔ حذف شدہ فائلیں: {count}۔", "Журнал процессов очищен. Удалено файлов: {count}.", "Prozessprotokoll geleert. Entfernte Dateien: {count}.", "プロセスログを消去しました。削除したファイル数：{count}。", "Process journal don clear. Files wey dem remove: {count}.", "تم مسح سجل العمليات. الملفات اللي اتمسحت: {count}."],
  clearFailed: ["Could not clear the process journal.", "无法清除进程日志。", "प्रोसेस लॉग साफ़ नहीं हो सका।", "No se pudo borrar el registro de procesos.", "تعذر مسح سجل العمليات.", "Impossible d’effacer le journal des processus.", "প্রসেস লগ মুছতে পারেনি।", "Não foi possível limpar o registro de processos.", "Jurnal proses tidak dapat dihapus.", "پروسیس لاگ صاف نہیں ہو سکا۔", "Не удалось очистить журнал процессов.", "Das Prozessprotokoll konnte nicht geleert werden.", "プロセスログを消去できませんでした。", "E no fit clear process journal.", "مقدرناش نمسح سجل العمليات."],
  refreshSuccess: ["Journal refreshed.", "日志已刷新。", "लॉग रीफ़्रेश हुआ।", "Registro actualizado.", "تم تحديث السجل.", "Journal actualisé.", "লগ রিফ্রেশ হয়েছে।", "Registro atualizado.", "Jurnal diperbarui.", "لاگ تازہ ہو گیا۔", "Журнал обновлён.", "Protokoll aktualisiert.", "ログを更新しました。", "Journal don refresh.", "السجل اتحدّث."],
  refreshFailed: ["Could not refresh the journal.", "无法刷新日志。", "लॉग रीफ़्रेश नहीं हो सका।", "No se pudo actualizar el registro.", "تعذر تحديث السجل.", "Impossible d’actualiser le journal.", "লগ রিফ্রেশ করা যায়নি।", "Não foi possível atualizar o registro.", "Jurnal tidak dapat diperbarui.", "لاگ تازہ نہیں ہو سکا۔", "Журнал не удалось обновить.", "Protokoll konnte nicht aktualisiert werden.", "ログを更新できませんでした。", "E no fit refresh journal.", "مقدرناش نحدّث السجل."],
  event: ["Event", "事件", "इवेंट", "Evento", "الحدث", "Événement", "ইভেন্ট", "Evento", "Peristiwa", "واقعہ", "Событие", "Ereignis", "イベント", "Event", "الحدث"],
  type: ["Type", "类型", "प्रकार", "Tipo", "النوع", "Type", "ধরন", "Tipo", "Jenis", "قسم", "Тип", "Typ", "種類", "Type", "النوع"],
  status: ["Status", "状态", "स्थिति", "Estado", "الحالة", "Statut", "অবস্থা", "Status", "Status", "حالت", "Статус", "Status", "状態", "Status", "الحالة"],
  time: ["Time", "时间", "समय", "Hora", "الوقت", "Heure", "সময়", "Hora", "Waktu", "وقت", "Время", "Zeit", "時刻", "Time", "الوقت"],
  task: ["Task", "任务", "कार्य", "Tarea", "المهمة", "Tâche", "কাজ", "Tarefa", "Tugas", "کام", "Задача", "Aufgabe", "タスク", "Task", "المهمة"],
  details: ["Details", "详情", "विवरण", "Detalles", "التفاصيل", "Détails", "বিস্তারিত", "Detalhes", "Detail", "تفصیلات", "Подробнее", "Details", "詳細", "Details", "التفاصيل"],
  empty: ["No records yet. Events will appear here after tasks run.", "暂无记录。任务运行后，事件会显示在这里。", "अभी कोई रिकॉर्ड नहीं है। कार्य चलने के बाद इवेंट यहाँ दिखेंगे।", "Aún no hay registros. Los eventos aparecerán aquí cuando se ejecuten tareas.", "لا توجد سجلات بعد. ستظهر الأحداث هنا بعد تشغيل المهام.", "Aucun enregistrement pour le moment. Les événements apparaîtront ici après l’exécution des tâches.", "এখনও কোনো রেকর্ড নেই। কাজ চালু হলে ইভেন্ট এখানে দেখা যাবে।", "Ainda não há registros. Os eventos aparecerão aqui após a execução das tarefas.", "Belum ada catatan. Peristiwa akan muncul di sini setelah tugas dijalankan.", "ابھی کوئی ریکارڈ نہیں۔ کام چلنے کے بعد واقعات یہاں آئیں گے۔", "Записей пока нет. События появятся здесь после запуска задач.", "Noch keine Einträge. Ereignisse erscheinen hier, sobald Aufgaben ausgeführt werden.", "まだ記録はありません。タスクを実行するとイベントがここに表示されます。", "No records yet. Events go show here after tasks run.", "مفيش سجلات لسه. الأحداث هتظهر هنا بعد تشغيل المهام."],
  runningStatus: ["running", "运行中", "चल रहा है", "en ejecución", "قيد التشغيل", "en cours", "চলছে", "em execução", "berjalan", "جاری", "выполняется", "läuft", "実行中", "running", "شغالة"],
  successStatus: ["success", "成功", "सफल", "correcto", "نجاح", "réussi", "সফল", "sucesso", "berhasil", "کامیاب", "успешно", "erfolgreich", "成功", "success", "نجح"],
  warningStatus: ["warning", "警告", "चेतावनी", "advertencia", "تحذير", "avertissement", "সতর্কতা", "aviso", "peringatan", "انتباہ", "предупреждение", "Warnung", "警告", "warning", "تحذير"],
  errorStatus: ["error", "错误", "त्रुटि", "error", "خطأ", "erreur", "ত্রুটি", "erro", "kesalahan", "خرابی", "ошибка", "Fehler", "エラー", "error", "خطأ"],
  failedStatus: ["failed", "失败", "विफल", "fallido", "فشل", "échec", "ব্যর্থ", "falhou", "gagal", "ناکام", "ошибка", "fehlgeschlagen", "失敗", "failed", "فشل"],
  cancelledStatus: ["cancelled", "已取消", "रद्द", "cancelado", "أُلغي", "annulé", "বাতিল", "cancelado", "dibatalkan", "منسوخ", "отменено", "abgebrochen", "キャンセル", "cancelled", "اتلغى"],
  imageTask: ["Images", "图像", "छवियाँ", "Imágenes", "الصور", "Images", "ছবি", "Imagens", "Gambar", "تصاویر", "Изображения", "Bilder", "画像", "Images", "الصور"],
  trainingTask: ["Training", "训练", "प्रशिक्षण", "Entrenamiento", "التدريب", "Entraînement", "প্রশিক্ষণ", "Treinamento", "Pelatihan", "تربیت", "Обучение", "Training", "学習", "Training", "التدريب"],
  networkTask: ["Network & servers", "网络和服务器", "नेटवर्क और सर्वर", "Red y servidores", "الشبكة والخوادم", "Réseau et serveurs", "নেটওয়ার্ক ও সার্ভার", "Rede e servidores", "Jaringan dan server", "نیٹ ورک اور سرور", "Сеть и серверы", "Netzwerk und Server", "ネットワークとサーバー", "Network and servers", "الشبكة والسيرفرات"],
  voiceTask: ["Voice", "语音", "आवाज़", "Voz", "الصوت", "Voix", "ভয়েস", "Voz", "Suara", "آواز", "Голос", "Sprache", "音声", "Voice", "الصوت"],
  videoTask: ["Video", "视频", "वीडियो", "Vídeo", "فيديو", "Vidéo", "ভিডিও", "Vídeo", "Video", "ویڈیو", "Видео", "Video", "動画", "Video", "فيديو"],
  audioTask: ["Audio", "音频", "ऑडियो", "Audio", "الصوت", "Audio", "অডিও", "Áudio", "Audio", "آڈیو", "Аудио", "Audio", "音声", "Audio", "الصوت"],
  otherTask: ["Other task", "其他任务", "अन्य कार्य", "Otra tarea", "مهمة أخرى", "Autre tâche", "অন্যান্য কাজ", "Outra tarefa", "Tugas lain", "دیگر کام", "Другая задача", "Andere Aufgabe", "その他のタスク", "Other task", "مهمة تانية"],
  technicalDetails: ["Technical details", "技术详情", "तकनीकी विवरण", "Detalles técnicos", "التفاصيل التقنية", "Détails techniques", "প্রযুক্তিগত বিবরণ", "Detalhes técnicos", "Detail teknis", "تکنیکی تفصیلات", "Технические сведения", "Technische Details", "技術的な詳細", "Technical details", "التفاصيل التقنية"],
  eventInfoFallback: ["Application event", "应用程序事件", "एप्लिकेशन इवेंट", "Evento de la aplicación", "حدث التطبيق", "Événement de l’application", "অ্যাপ্লিকেশন ইভেন্ট", "Evento do aplicativo", "Peristiwa aplikasi", "ایپلیکیشن ایونٹ", "Событие приложения", "Anwendungsereignis", "アプリケーションイベント", "App event", "حدث التطبيق"],
  eventWarningFallback: ["Application warning", "应用程序警告", "एप्लिकेशन चेतावनी", "Advertencia de la aplicación", "تحذير من التطبيق", "Avertissement de l’application", "অ্যাপ্লিকেশন সতর্কতা", "Aviso do aplicativo", "Peringatan aplikasi", "ایپلیکیشن وارننگ", "Предупреждение приложения", "Anwendungswarnung", "アプリケーションの警告", "App warning", "تحذير من التطبيق"],
  eventErrorFallback: ["Application error", "应用程序错误", "एप्लिकेशन त्रुटि", "Error de la aplicación", "خطأ في التطبيق", "Erreur de l’application", "অ্যাপ্লিকেশন ত্রুটি", "Erro do aplicativo", "Kesalahan aplikasi", "ایپلیکیشن کی خرابی", "Ошибка приложения", "Anwendungsfehler", "アプリケーションエラー", "App error", "خطأ في التطبيق"],
};

const INDEX = new Map<string, number>(LOCALES.map((locale, index) => [locale, index]));
const COPY = Object.fromEntries(LOCALES.map((locale, index) => [locale, Object.fromEntries(
  Object.entries(ROWS).map(([key, row]) => [key, row[index]]),
)])) as Record<AppLocale, JournalCopy>;

export function getJournalCopy(language: string): JournalCopy {
  return COPY[(INDEX.has(language) ? language : "en") as AppLocale];
}

export function getJournalStatusLabel(status: string, copy: JournalCopy): string {
  switch (status.toLowerCase()) {
    case "running": return copy.runningStatus;
    case "success": case "completed": return copy.successStatus;
    case "warning": return copy.warningStatus;
    case "error": return copy.errorStatus;
    case "failed": return copy.failedStatus;
    case "cancelled": return copy.cancelledStatus;
    default: return copy.errorStatus;
  }
}

export function getJournalTaskLabel(taskType: string, copy: JournalCopy): string {
  switch (taskType) {
    case "image_generation": return copy.imageTask;
    case "training": return copy.trainingTask;
    case "network": case "server": return copy.networkTask;
    case "voice": return copy.voiceTask;
    case "video_generation": return copy.videoTask;
    case "audio_generation": return copy.audioTask;
    default: return copy.otherTask;
  }
}


export function getJournalEventFallback(level: string, copy: JournalCopy): string {
  switch (level.toLowerCase()) {
    case "error": return copy.eventErrorFallback;
    case "warning": return copy.eventWarningFallback;
    default: return copy.eventInfoFallback;
  }
}
