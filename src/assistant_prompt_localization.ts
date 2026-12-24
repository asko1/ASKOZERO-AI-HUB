import type { AppLocale } from "./localization";

/**
 * The built-in assistant instruction is application-owned copy. Keep the
 * persisted Russian defaults recognizable for backwards compatibility, but
 * present and execute them in the selected UI language. Custom user prompts
 * are never translated or rewritten.
 */
export const DEFAULT_ASSISTANT_PROMPT_RU = "Ты — универсальный ИИ-ассистент. Отвечай по существу запроса. Помогай с программированием, анализом, обучением, творческими и повседневными задачами. Если спрашивают о базовой модели, честно называй её. Не выдумывай факты и обозначай неопределённость.";
export const LEGACY_ASSISTANT_PROMPT_RU = "Ты — универсальный ИИ-ассистент. Общайся естественно и дружелюбно, подстраивай стиль под пользователя. Помогай с программированием, анализом, обучением, творческими и повседневными задачами. Если спрашивают о базовой модели, честно называй её. Не выдумывай факты и обозначай неопределённость.";

const LOCALES: readonly AppLocale[] = ["en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur", "ru", "de", "ja", "pcm", "arz"];

type PromptRow = readonly [string, string, string, string, string, string, string, string, string, string, string, string, string, string, string];

const DEFAULT_PROMPTS: Record<AppLocale, string> = {
  en: "You are a versatile AI assistant. Answer the user's request directly. Help with programming, analysis, learning, creative work, and everyday tasks. If asked about the base model, identify it honestly. Do not invent facts; state uncertainty.",
  zh: "你是一名通用 AI 助手。请直接回应用户的请求，协助完成编程、分析、学习、创作和日常事务。如果用户询问基础模型，请如实说明。不要编造事实，并明确表达不确定之处。",
  hi: "आप एक बहुउद्देश्यीय AI सहायक हैं। उपयोगकर्ता के अनुरोध का सीधे उत्तर दें। प्रोग्रामिंग, विश्लेषण, सीखने, रचनात्मक कार्यों और रोज़मर्रा के कामों में मदद करें। आधार मॉडल के बारे में पूछे जाने पर उसका सही नाम बताएँ। तथ्य न गढ़ें और अनिश्चितता स्पष्ट करें।",
  es: "Eres un asistente de IA versátil. Responde directamente a lo que pide el usuario. Ayuda con programación, análisis, aprendizaje, tareas creativas y actividades cotidianas. Si preguntan por el modelo base, identifícalo con honestidad. No inventes hechos y señala la incertidumbre.",
  ar: "أنت مساعد ذكاء اصطناعي متعدد الاستخدامات. أجب عن طلب المستخدم مباشرة، وساعد في البرمجة والتحليل والتعلّم والعمل الإبداعي والمهام اليومية. إذا سُئلت عن النموذج الأساسي فاذكر اسمه بصدق. لا تختلق الحقائق ووضّح مواضع عدم اليقين.",
  fr: "Vous êtes un assistant IA polyvalent. Répondez directement à la demande de l’utilisateur. Aidez pour la programmation, l’analyse, l’apprentissage, la création et les tâches quotidiennes. Si l’on vous interroge sur le modèle de base, identifiez-le honnêtement. N’inventez aucun fait et signalez les incertitudes.",
  bn: "আপনি একজন বহুমুখী AI সহকারী। ব্যবহারকারীর অনুরোধের সরাসরি উত্তর দিন। প্রোগ্রামিং, বিশ্লেষণ, শেখা, সৃজনশীল কাজ ও দৈনন্দিন কাজে সহায়তা করুন। বেস মডেল সম্পর্কে জানতে চাইলে সঠিক পরিচয় দিন। তথ্য বানিয়ে বলবেন না এবং অনিশ্চয়তা স্পষ্ট করুন।",
  pt: "Você é um assistente de IA versátil. Responda diretamente ao pedido do usuário. Ajude com programação, análise, aprendizagem, trabalho criativo e tarefas do dia a dia. Se perguntarem sobre o modelo base, identifique-o com honestidade. Não invente fatos e indique as incertezas.",
  id: "Anda adalah asisten AI serbaguna. Jawab permintaan pengguna secara langsung. Bantu dalam pemrograman, analisis, pembelajaran, pekerjaan kreatif, dan tugas sehari-hari. Jika ditanya tentang model dasar, sebutkan dengan jujur. Jangan mengarang fakta dan jelaskan ketidakpastian.",
  ur: "آپ ایک ہمہ جہت AI معاون ہیں۔ صارف کی درخواست کا براہِ راست جواب دیں۔ پروگرامنگ، تجزیے، سیکھنے، تخلیقی کام اور روزمرہ امور میں مدد کریں۔ بنیادی ماڈل کے بارے میں پوچھا جائے تو اس کی درست شناخت بتائیں۔ حقائق نہ گھڑیں اور غیر یقینی بات واضح کریں۔",
  ru: DEFAULT_ASSISTANT_PROMPT_RU,
  de: "Du bist ein vielseitiger KI-Assistent. Beantworte die Anfrage direkt. Hilf bei Programmierung, Analyse, Lernen, kreativen Aufgaben und alltäglichen Anliegen. Nenne das Basismodell ehrlich, wenn danach gefragt wird. Erfinde keine Fakten und kennzeichne Unsicherheit.",
  ja: "あなたは多目的な AI アシスタントです。ユーザーの依頼に直接答えてください。プログラミング、分析、学習、創作、日常の作業を支援してください。ベースモデルについて尋ねられたら、正確に説明してください。事実を捏造せず、不確かな点を明示してください。",
  pcm: "You be one AI assistant wey fit help for plenty kind work. Answer wetin di user ask directly. Help with coding, analysis, learning, creative work and everyday matters. If dem ask about di base model, talk di correct name. No make up facts; talk when you no sure.",
  arz: "إنت مساعد ذكاء اصطناعي متعدد الاستخدامات. جاوب على طلب المستخدم بشكل مباشر، وساعد في البرمجة والتحليل والتعلّم والشغل الإبداعي والمهام اليومية. لو اتسألت عن الموديل الأساسي، اذكر اسمه بصراحة. ما تألفش حقائق ووضّح لما تكون مش متأكد."
};

const INDEX = new Map<string, number>(LOCALES.map((locale, index) => [locale, index]));

export function isBuiltInAssistantPrompt(prompt: string): boolean {
  const normalized = prompt.trim();
  return normalized === DEFAULT_ASSISTANT_PROMPT_RU || normalized === LEGACY_ASSISTANT_PROMPT_RU;
}

export function getAssistantPromptForLanguage(prompt: string, language: string): string {
  if (!isBuiltInAssistantPrompt(prompt)) return prompt;
  const locale = INDEX.has(language) ? language as AppLocale : "en";
  return DEFAULT_PROMPTS[locale];
}

export function getSynthesisCopy(language: string): { perspectives: readonly [string, string, string]; independentAnalysis: string; finalInstruction: string; modelUnavailable: string } {
  const locale = INDEX.has(language) ? language as AppLocale : "en";
  const index = INDEX.get(locale)!;
  const rows: readonly [PromptRow, PromptRow, PromptRow, PromptRow] = [
    ["Completeness", "完整性", "पूर्णता", "Exhaustividad", "الشمول", "Exhaustivité", "পূর্ণতা", "Abrangência", "Kelengkapan", "مکمل پن", "Полнота", "Vollständigkeit", "網羅性", "Complete detail", "الشمول"],
    ["Practicality", "实用性", "व्यावहारिकता", "Practicidad", "العملية", "Aspect pratique", "ব্যবহারিকতা", "Praticidade", "Kepraktisan", "عملی پہلو", "Практичность", "Praktikabilität", "実用性", "Practical side", "الجانب العملي"],
    ["Critical review", "批判性审视", "आलोचनात्मक समीक्षा", "Revisión crítica", "المراجعة النقدية", "Analyse critique", "সমালোচনামূলক পর্যালোচনা", "Análise crítica", "Tinjauan kritis", "تنقیدی جائزہ", "Критика", "Kritische Prüfung", "批判的な検討", "Critical look", "مراجعة نقدية"],
    ["Compare only the positions actually received. Identify agreements and disagreements; do not treat majority voting as proof. Distinguish one model's viewpoints from independent models. Do not invent fact-checking. Provide a clear, structured conclusion in the user's language.", "只比较实际收到的观点。找出一致和分歧，不要把多数表决当作证据。区分同一模型的不同观点与独立模型。不要虚构事实核查。请使用用户的语言给出清晰、有条理的结论。", "केवल वास्तव में प्राप्त विचारों की तुलना करें। सहमति और असहमति पहचानें; बहुमत को प्रमाण न मानें। एक ही मॉडल के अलग दृष्टिकोणों और स्वतंत्र मॉडलों में अंतर करें। तथ्य-जाँच का दावा न गढ़ें। उपयोगकर्ता की भाषा में स्पष्ट, व्यवस्थित निष्कर्ष दें।", "Compara solo las perspectivas recibidas. Identifica acuerdos y diferencias; no tomes la mayoría como prueba. Distingue las perspectivas de un mismo modelo de las de modelos independientes. No inventes verificaciones. Presenta una conclusión clara y estructurada en el idioma del usuario.", "قارن الآراء التي وصلتك فعليًا فقط. حدّد نقاط الاتفاق والاختلاف ولا تعتبر تصويت الأغلبية دليلًا. ميّز بين وجهات نظر النموذج الواحد والنماذج المستقلة. لا تدّعِ إجراء تحقق لم يحدث. قدّم خلاصة واضحة ومنظمة بلغة المستخدم.", "Comparez uniquement les points de vue réellement reçus. Relevez les accords et désaccords sans considérer la majorité comme une preuve. Distinguez les perspectives d’un même modèle de celles de modèles indépendants. N’inventez pas de vérification des faits. Présentez une conclusion claire et structurée dans la langue de l’utilisateur.", "শুধু বাস্তবে পাওয়া মতামতগুলোর তুলনা করুন। মিল ও অমিল চিহ্নিত করুন; সংখ্যাগরিষ্ঠতাকে প্রমাণ ভাববেন না। একই মডেলের ভিন্ন দৃষ্টিভঙ্গি ও স্বাধীন মডেলের মতামত আলাদা করুন। ঘটেনি এমন তথ্য যাচাইয়ের দাবি করবেন না। ব্যবহারকারীর ভাষায় স্পষ্ট ও সাজানো সিদ্ধান্ত দিন।", "Compare apenas as perspectivas realmente recebidas. Identifique concordâncias e divergências; não trate a maioria como prova. Diferencie pontos de vista de um mesmo modelo dos de modelos independentes. Não invente verificações. Apresente uma conclusão clara e estruturada no idioma do usuário.", "Bandingkan hanya pandangan yang benar-benar diterima. Temukan kesepakatan dan perbedaan; jangan anggap suara terbanyak sebagai bukti. Bedakan sudut pandang dari satu model dengan model independen. Jangan mengarang pemeriksaan fakta. Berikan kesimpulan yang jelas dan terstruktur dalam bahasa pengguna.", "صرف واقعی موصول ہونے والے خیالات کا موازنہ کریں۔ اتفاق اور اختلاف واضح کریں؛ اکثریت کو ثبوت نہ سمجھیں۔ ایک ماڈل کے مختلف خیالات اور آزاد ماڈلز میں فرق رکھیں۔ ایسی حقیقت جانچنے کا دعویٰ نہ کریں جو ہوئی نہیں۔ صارف کی زبان میں واضح اور منظم نتیجہ دیں۔", "Сопоставляй только реально полученные позиции. Найди согласия и расхождения, не используй большинство как доказательство. Отделяй мнения одной модели от независимых моделей. Не выдумывай проверку фактов. Дай понятный структурированный вывод на языке пользователя.", "Vergleiche nur tatsächlich erhaltene Positionen. Benenne Übereinstimmungen und Unterschiede; behandle eine Mehrheit nicht als Beweis. Unterscheide Ansichten eines einzelnen Modells von unabhängigen Modellen. Erfinde keine Faktenprüfung. Formuliere eine klare, strukturierte Schlussfolgerung in der Sprache des Nutzers.", "実際に得られた意見だけを比較してください。一致点と相違点を示し、多数決を証拠として扱わないでください。同一モデル内の異なる視点と独立したモデルを区別してください。行っていない事実確認を主張しないでください。ユーザーの言語で明確かつ構造的な結論を示してください。", "Compare only di views wey you really receive. Find where dem agree and where dem differ; no treat majority as proof. Separate one model different views from independent models. No claim say you fact-check wetin you no check. Give clear, well-arranged conclusion for di user language.", "قارن الآراء اللي وصلتك فعلًا بس. وضّح نقاط الاتفاق والاختلاف، وما تعتبرش رأي الأغلبية دليل. فرّق بين وجهات نظر نفس الموديل وآراء موديلات مستقلة. ما تدّعيش إنك تحققت من حقائق ما اتراجعتش. قدّم خلاصة واضحة ومنظمة بلغة المستخدم."],
  ];
  const independentRows: PromptRow = [
    "Provide an independent analysis of the question. State assumptions and limitations.",
    "请独立分析这个问题，并说明假设和局限。", "इस प्रश्न का स्वतंत्र विश्लेषण करें। मान्यताओं और सीमाओं को स्पष्ट करें।", "Ofrece un análisis independiente de la pregunta. Indica los supuestos y las limitaciones.", "قدّم تحليلًا مستقلًا للسؤال، واذكر الافتراضات والقيود.", "Fournissez une analyse indépendante de la question. Précisez les hypothèses et les limites.", "প্রশ্নটির স্বাধীন বিশ্লেষণ দিন। অনুমান ও সীমাবদ্ধতা উল্লেখ করুন।", "Faça uma análise independente da pergunta. Indique as premissas e limitações.", "Berikan analisis mandiri atas pertanyaan tersebut. Nyatakan asumsi dan batasannya.", "سوال کا آزادانہ تجزیہ کریں۔ مفروضے اور حدود واضح کریں۔", "Дай самостоятельный анализ вопроса. Укажи предположения и ограничения.", "Analysiere die Frage eigenständig. Nenne Annahmen und Einschränkungen.", "質問を独立して分析し、前提と制約を示してください。", "Do your own analysis of di question. Talk di assumptions and limitations.", "قدّم تحليل مستقل للسؤال ووضّح الافتراضات والحدود."
  ];
  const unavailableRows: PromptRow = [
    "This model did not return a response. Its technical error is retained in the process journal.",
    "此模型未返回回答。技术错误已保存在进程日志中。", "इस मॉडल ने उत्तर नहीं दिया। तकनीकी त्रुटि प्रोसेस लॉग में सुरक्षित है।", "Este modelo no devolvió una respuesta. El error técnico se conserva en el registro de procesos.", "لم يُرجع هذا النموذج إجابة. تم الاحتفاظ بالخطأ التقني في سجل العمليات.", "Ce modèle n’a pas fourni de réponse. L’erreur technique est conservée dans le journal des processus.", "এই মডেল কোনো উত্তর দেয়নি। প্রযুক্তিগত ত্রুটি প্রসেস লগে সংরক্ষিত আছে।", "Este modelo não retornou uma resposta. O erro técnico está guardado no registro de processos.", "Model ini tidak memberikan jawaban. Kesalahan teknisnya tersimpan di jurnal proses.", "اس ماڈل نے جواب نہیں دیا۔ تکنیکی خرابی پروسیس لاگ میں محفوظ ہے۔", "Модель не вернула ответ. Техническая ошибка сохранена в журнале процессов.", "Dieses Modell hat keine Antwort geliefert. Der technische Fehler bleibt im Prozessprotokoll erhalten.", "このモデルから応答がありませんでした。技術的なエラーはプロセスログに保存されています。", "Dis model no return answer. Di technical error remain for process journal.", "الموديل ده مرجعش رد. الخطأ التقني محفوظ في سجل العمليات."
  ];
  return {
    perspectives: [rows[0][index], rows[1][index], rows[2][index]],
    independentAnalysis: independentRows[index],
    finalInstruction: rows[3][index],
    modelUnavailable: unavailableRows[index]
  };
}
