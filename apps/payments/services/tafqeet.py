"""
Arabic Number to Words (Tafqeet / تفقيط الأرقام باللغة العربية)
Converts monetary amounts and numeric values into written Arabic words.
"""
from decimal import Decimal, ROUND_HALF_UP

class ArabicNumberToWords:
    """محول الأرقام إلى نصوص باللغة العربية مع تفقيط العملات"""

    ONES = [
        "", "واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة",
        "عشرة", "أحد عشر", "اثنا عشر", "ثلاثة عشر", "أربعة عشر", "خمسة عشر",
        "ستة عشر", "سبعة عشر", "ثمانية عشر", "تسعة عشر"
    ]

    TENS = [
        "", "", "عشرون", "ثلاثون", "أربعون", "خمسون", "ستون", "سبعون", "ثمانون", "تسعون"
    ]

    HUNDREDS = [
        "", "مائة", "مائتان", "ثلاثمائة", "أربعمائة", "خمسمائة", "ستمائة", "سبعمائة", "ثمانمائة", "تسعمائة"
    ]

    CURRENCIES = {
        'EGP': {
            'main_singular': 'جنيه مصري',
            'main_dual': 'جنيهان مصريان',
            'main_plural': 'جنيهات مصرية',
            'sub_singular': 'قرش',
            'sub_dual': 'قرشان',
            'sub_plural': 'قروش',
            'sub_ratio': 100
        },
        'SAR': {
            'main_singular': 'ريال سعودي',
            'main_dual': 'ريالان سعوديان',
            'main_plural': 'ريالات سعودية',
            'sub_singular': 'هللة',
            'sub_dual': 'هللتان',
            'sub_plural': 'هللات',
            'sub_ratio': 100
        },
        'AED': {
            'main_singular': 'درهم إماراتي',
            'main_dual': 'درهمان إماراتيان',
            'main_plural': 'دراهم إماراتية',
            'sub_singular': 'فلس',
            'sub_dual': 'فلسان',
            'sub_plural': 'فلوس',
            'sub_ratio': 100
        },
        'USD': {
            'main_singular': 'دولار أمريكي',
            'main_dual': 'دولاران أمريكيان',
            'main_plural': 'دولارات أمريكية',
            'sub_singular': 'سنت',
            'sub_dual': 'سنتان',
            'sub_plural': 'سنتات',
            'sub_ratio': 100
        },
    }

    @classmethod
    def _convert_group(cls, number: int) -> str:
        """Convert a 3-digit group (0-999) to Arabic words"""
        if number == 0:
            return ""

        words = []
        hundreds = number // 100
        remainder = number % 100

        if hundreds > 0:
            words.append(cls.HUNDREDS[hundreds])

        if remainder > 0:
            if remainder < 20:
                words.append(cls.ONES[remainder])
            else:
                tens = remainder // 10
                ones = remainder % 10
                if ones > 0:
                    words.append(f"{cls.ONES[ones]} و{cls.TENS[tens]}")
                else:
                    words.append(cls.TENS[tens])

        return " و".join(words)

    @classmethod
    def number_to_words(cls, number: int) -> str:
        """تحويل رقم صحيح كبير إلى كلمات عربية"""
        if number == 0:
            return "صفر"

        if number < 0:
            return f"سالب {cls.number_to_words(abs(number))}"

        parts = []

        # Trillions
        trillions = (number // 10**12) % 1000
        if trillions == 1:
            parts.append("تريليون")
        elif trillions == 2:
            parts.append("تريليونان")
        elif 3 <= trillions <= 10:
            parts.append(f"{cls._convert_group(trillions)} تريليونات")
        elif trillions > 10:
            parts.append(f"{cls._convert_group(trillions)} تريليون")

        # Billions (مليارات)
        billions = (number // 10**9) % 1000
        if billions == 1:
            parts.append("مليار")
        elif billions == 2:
            parts.append("ملياران")
        elif 3 <= billions <= 10:
            parts.append(f"{cls._convert_group(billions)} مليارات")
        elif billions > 10:
            parts.append(f"{cls._convert_group(billions)} مليار")

        # Millions (ملايين)
        millions = (number // 10**6) % 1000
        if millions == 1:
            parts.append("مليون")
        elif millions == 2:
            parts.append("مليونان")
        elif 3 <= millions <= 10:
            parts.append(f"{cls._convert_group(millions)} ملايين")
        elif millions > 10:
            parts.append(f"{cls._convert_group(millions)} مليون")

        # Thousands (آلاف)
        thousands = (number // 10**3) % 1000
        if thousands == 1:
            parts.append("ألف")
        elif thousands == 2:
            parts.append("ألفان")
        elif 3 <= thousands <= 10:
            parts.append(f"{cls._convert_group(thousands)} آلاف")
        elif thousands > 10:
            parts.append(f"{cls._convert_group(thousands)} ألف")

        # Remaining units (0-999)
        units = number % 1000
        if units > 0:
            parts.append(cls._convert_group(units))

        return " و".join(parts)

    @classmethod
    def tafqeet(cls, amount, currency_code: str = 'EGP', with_prefix: bool = True, with_suffix: bool = True) -> str:
        """
        تفقيط كامل للمبلغ المالي مع العملة وأجزاء العملة
        مثال: 1500000 -> فقط مليون وخمسمائة ألف جنيه مصري لا غير
        """
        if amount is None or str(amount).strip() == '':
            return ""

        try:
            val = Decimal(str(amount)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        except Exception:
            return str(amount)

        if val == 0:
            return "فقط صفر جنيه لا غير" if with_prefix and with_suffix else "صفر"

        curr = cls.CURRENCIES.get(currency_code.upper(), cls.CURRENCIES['EGP'])

        integer_part = int(val)
        fraction_part = int(round((val - integer_part) * curr['sub_ratio']))

        words = []

        if integer_part > 0:
            int_words = cls.number_to_words(integer_part)
            if integer_part == 1:
                words.append(curr['main_singular'])
            elif integer_part == 2:
                words.append(curr['main_dual'])
            elif 3 <= integer_part <= 10:
                words.append(f"{int_words} {curr['main_plural']}")
            else:
                words.append(f"{int_words} {curr['main_singular']}")

        if fraction_part > 0:
            frac_words = cls.number_to_words(fraction_part)
            if fraction_part == 1:
                frac_str = curr['sub_singular']
            elif fraction_part == 2:
                frac_str = curr['sub_dual']
            elif 3 <= fraction_part <= 10:
                frac_str = f"{frac_words} {curr['sub_plural']}"
            else:
                frac_str = f"{frac_words} {curr['sub_singular']}"

            if words:
                words.append(f"و{frac_str}")
            else:
                words.append(frac_str)

        result = " ".join(words)

        if with_prefix:
            result = f"فقط {result}"
        if with_suffix:
            result = f"{result} لا غير"

        return result


def tafqeet(amount, currency_code: str = 'EGP', with_prefix: bool = True, with_suffix: bool = True) -> str:
    """Helper function for quick usage in templates and views."""
    return ArabicNumberToWords.tafqeet(amount, currency_code, with_prefix=with_prefix, with_suffix=with_suffix)

