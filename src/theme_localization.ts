export interface ThemeUiCopy {
  appearance: string;
  darkEmerald: string;
  lightBlue: string;
  note: string;
}

const THEME_COPY: Record<string, ThemeUiCopy> = {
  en: { appearance: "Appearance", darkEmerald: "Dark emerald", lightBlue: "Light blue", note: "The appearance choice is saved on this device." },
  zh: { appearance: "外观", darkEmerald: "深翡翠色", lightBlue: "浅蓝色", note: "外观设置保存在此设备上。" },
  hi: { appearance: "दिखावट", darkEmerald: "गहरा पन्ना", lightBlue: "हल्का नीला", note: "दिखावट का चयन इस डिवाइस पर सहेजा जाता है।" },
  es: { appearance: "Apariencia", darkEmerald: "Esmeralda oscuro", lightBlue: "Azul claro", note: "La apariencia se guarda en este dispositivo." },
  ar: { appearance: "المظهر", darkEmerald: "زمردي داكن", lightBlue: "أزرق فاتح", note: "يتم حفظ المظهر على هذا الجهاز." },
  fr: { appearance: "Apparence", darkEmerald: "Émeraude sombre", lightBlue: "Bleu clair", note: "Le choix d’apparence est enregistré sur cet appareil." },
  bn: { appearance: "চেহারা", darkEmerald: "গাঢ় পান্না", lightBlue: "হালকা নীল", note: "চেহারার পছন্দ এই ডিভাইসে সংরক্ষিত হয়।" },
  pt: { appearance: "Aparência", darkEmerald: "Esmeralda escuro", lightBlue: "Azul claro", note: "A aparência é salva neste dispositivo." },
  id: { appearance: "Tampilan", darkEmerald: "Zamrud gelap", lightBlue: "Biru muda", note: "Pilihan tampilan disimpan di perangkat ini." },
  ur: { appearance: "ظاہری شکل", darkEmerald: "گہرا زمردی", lightBlue: "ہلکا نیلا", note: "ظاہری شکل کا انتخاب اسی ڈیوائس پر محفوظ ہوتا ہے۔" },
  ru: { appearance: "Оформление", darkEmerald: "Тёмный изумруд", lightBlue: "Светло-синяя", note: "Выбор оформления сохраняется на этом устройстве." },
  de: { appearance: "Erscheinungsbild", darkEmerald: "Dunkles Smaragd", lightBlue: "Hellblau", note: "Die Darstellung wird auf diesem Gerät gespeichert." },
  ja: { appearance: "外観", darkEmerald: "ダークエメラルド", lightBlue: "ライトブルー", note: "外観の設定はこの端末に保存されます。" },
  pcm: { appearance: "How e dey look", darkEmerald: "Dark emerald", lightBlue: "Light blue", note: "The look wey you choose go save for this device." },
  arz: { appearance: "الشكل", darkEmerald: "زمردي غامق", lightBlue: "أزرق فاتح", note: "اختيار الشكل بيتحفظ على الجهاز ده." },
};

export function getThemeUiCopy(language: string): ThemeUiCopy {
  return THEME_COPY[language] ?? THEME_COPY.en;
}
