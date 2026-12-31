export interface ThemeUiCopy {
  appearance: string;
  darkEmerald: string;
  lightBlue: string;
  darkDescription: string;
  lightDescription: string;
  note: string;
}

const THEME_COPY: Record<string, ThemeUiCopy> = {
  en: { appearance: 'Appearance', darkEmerald: 'Dark theme', lightBlue: 'Light theme', darkDescription: 'Deep graphite surfaces with restrained emerald accents.', lightDescription: 'Layered whites, calm blue surfaces and clear contrast.', note: 'The appearance choice is saved on this device.' },
  zh: { appearance: '外观', darkEmerald: '深色主题', lightBlue: '浅色主题', darkDescription: '深色石墨界面，搭配克制的翡翠色点缀。', lightDescription: '层次分明的白色界面、柔和蓝色点缀与清晰对比。', note: '外观设置保存在此设备上。' },
  hi: { appearance: 'दिखावट', darkEmerald: 'डार्क थीम', lightBlue: 'लाइट थीम', darkDescription: 'गहरे ग्रेफाइट सतहों पर संयमित पन्ना रंग के संकेत।', lightDescription: 'परतदार सफेद सतहें, शांत नीले संकेत और स्पष्ट कंट्रास्ट।', note: 'दिखावट का चयन इस डिवाइस पर सहेजा जाता है।' },
  es: { appearance: 'Apariencia', darkEmerald: 'Tema oscuro', lightBlue: 'Tema claro', darkDescription: 'Superficies grafito profundas con acentos esmeralda discretos.', lightDescription: 'Blancos en capas, acentos azules suaves y contraste claro.', note: 'La apariencia se guarda en este dispositivo.' },
  ar: { appearance: 'المظهر', darkEmerald: 'سمة داكنة', lightBlue: 'سمة فاتحة', darkDescription: 'أسطح غرافيتية عميقة بلمسات زمردية هادئة.', lightDescription: 'طبقات بيضاء ولمسات زرقاء هادئة وتباين واضح.', note: 'يتم حفظ المظهر على هذا الجهاز.' },
  fr: { appearance: 'Apparence', darkEmerald: 'Thème sombre', lightBlue: 'Thème clair', darkDescription: 'Surfaces graphite profondes avec des accents émeraude discrets.', lightDescription: 'Blancs superposés, accents bleus doux et contraste net.', note: 'Le choix d’apparence est enregistré sur cet appareil.' },
  bn: { appearance: 'চেহারা', darkEmerald: 'গাঢ় থিম', lightBlue: 'হালকা থিম', darkDescription: 'সংযত পান্না রঙের ছোঁয়াসহ গভীর গ্রাফাইট পৃষ্ঠ।', lightDescription: 'স্তরযুক্ত সাদা পৃষ্ঠ, শান্ত নীল আভা ও স্পষ্ট বৈপরীত্য।', note: 'চেহারার পছন্দ এই ডিভাইসে সংরক্ষিত হয়।' },
  pt: { appearance: 'Aparência', darkEmerald: 'Tema escuro', lightBlue: 'Tema claro', darkDescription: 'Superfícies grafite profundas com detalhes esmeralda discretos.', lightDescription: 'Brancos em camadas, detalhes azuis suaves e contraste nítido.', note: 'A aparência é salva neste dispositivo.' },
  id: { appearance: 'Tampilan', darkEmerald: 'Tema gelap', lightBlue: 'Tema terang', darkDescription: 'Permukaan grafit gelap dengan aksen zamrud yang halus.', lightDescription: 'Lapisan putih, aksen biru lembut, dan kontras yang jelas.', note: 'Pilihan tampilan disimpan di perangkat ini.' },
  ur: { appearance: 'ظاہری شکل', darkEmerald: 'گہری تھیم', lightBlue: 'ہلکی تھیم', darkDescription: 'گہری گریفائٹ سطحیں اور ہلکے زمردی رنگ کے اشارے۔', lightDescription: 'سفید سطحوں کی تہیں، نرم نیلے اشارے اور واضح تضاد۔', note: 'ظاہری شکل کا انتخاب اسی ڈیوائس پر محفوظ ہوتا ہے۔' },
  ru: { appearance: 'Оформление', darkEmerald: 'Темная тема', lightBlue: 'Светлая тема', darkDescription: 'Графитовые поверхности и сдержанные изумрудные акценты.', lightDescription: 'Светлые поверхности, спокойные синие акценты и чёткий контраст.', note: 'Выбор темы сохраняется на этом устройстве.' },
  de: { appearance: 'Erscheinungsbild', darkEmerald: 'Dunkles Design', lightBlue: 'Helles Design', darkDescription: 'Tiefe Graphitflächen mit dezenten Smaragdakzenten.', lightDescription: 'Geschichtete Weißtöne, ruhige blaue Akzente und klare Kontraste.', note: 'Die Darstellung wird auf diesem Gerät gespeichert.' },
  ja: { appearance: '外観', darkEmerald: 'ダークテーマ', lightBlue: 'ライトテーマ', darkDescription: '深いグラファイトの面に控えめなエメラルドのアクセント。', lightDescription: '重なりのある白、穏やかな青のアクセント、明確なコントラスト。', note: '外観の設定はこの端末に保存されます。' },
  pcm: { appearance: 'How e dey look', darkEmerald: 'Dark theme', lightBlue: 'Light theme', darkDescription: 'Deep graphite surfaces with small emerald touches.', lightDescription: 'Layered white surfaces, calm blue touches and clear contrast.', note: 'The look wey you choose go save for this device.' },
  arz: { appearance: 'الشكل', darkEmerald: 'سمة غامقة', lightBlue: 'سمة فاتحة', darkDescription: 'سطوح جرافيت غامقة بلمسات زمردي هادية.', lightDescription: 'درجات أبيض بطبقات ولمسات أزرق هادية وتباين واضح.', note: 'اختيار الشكل بيتحفظ على الجهاز ده.' },
};

export function getThemeUiCopy(language: string): ThemeUiCopy {
  return THEME_COPY[language] ?? THEME_COPY.en;
}
