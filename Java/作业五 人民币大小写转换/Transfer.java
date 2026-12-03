import java.util.Scanner;

public class Transfer {
    static final String DIGITS = "零壹贰叁肆伍陆柒捌玖";
    static final String[] UNITS = {"", "拾", "佰", "仟"};
    static final String[] GROUP_UNITS = {"亿", "万", ""};
    static final int[] GROUP_DIVISORS = {100_000_000, 10_000, 1};
    static final long MAX_AMOUNT = 999_999_999_999L;
    static final String INVALID = "输入格式不正确";

    public static void main(String[] args) {
        try (Scanner sc = new Scanner(System.in, "GBK")) {
            String a = sc.hasNextLine() ? sc.nextLine().trim() : "";

            // 只允许单独的0，或者不以0开头的正整数
            if (a.matches("0|[1-9][0-9]*")) {
                try {
                    long amount = Long.parseLong(a);
                    System.out.println(
                            amount <= MAX_AMOUNT ? toUpper(amount) : INVALID
                    );
                } catch (NumberFormatException e) {
                    System.out.println(INVALID);
                }
            } else {
                long amount = parseUpper(a);
                System.out.println(
                        amount >= 0 ? Long.toString(amount) : INVALID
                );
            }
        }
    }

    // 将一个四位以内的分组转换为大写
    static void appendGroup(StringBuilder result, int group) {
        int divisor = 1000;
        boolean started = false;
        boolean needZero = false;

        for (int position = 3; position >= 0; position--) {
            int digit = group / divisor % 10;
            divisor /= 10;

            if (digit == 0) {
                if (started) {
                    needZero = true;
                }
                continue;
            }

            if (needZero) {
                result.append('零');
                needZero = false;
            }

            result.append(DIGITS.charAt(digit));
            result.append(UNITS[position]);
            started = true;
        }
    }

    static String toUpper(long amount) {
        return toUpper(amount, true);
    }

    // extraZero控制是否在上一分组末位为零时补零
    static String toUpper(long amount, boolean extraZero) {
        if (amount == 0) {
            return "零元整";
        }

        StringBuilder result = new StringBuilder();
        boolean skippedGroup = false;
        int previousGroup = 0;

        for (int i = 0; i < GROUP_DIVISORS.length; i++) {
            int group = (int) (amount / GROUP_DIVISORS[i] % 10_000);

            if (group == 0) {
                if (result.length() > 0) {
                    skippedGroup = true;
                }
                continue;
            }

            if (result.length() > 0) {
                boolean needZero = skippedGroup
                        || group < 1000
                        || (extraZero && previousGroup % 10 == 0);

                if (needZero) {
                    result.append('零');
                }
            }

            appendGroup(result, group);
            result.append(GROUP_UNITS[i]);

            previousGroup = group;
            skippedGroup = false;
        }

        return result.append("元整").toString();
    }

    // 将大写金额转换为整数，格式错误时返回-1
    static long parseUpper(String text) {
        if (!text.matches("[零壹贰叁肆伍陆柒捌玖拾佰仟万亿]+元整")) {
            return -1;
        }

        long total = 0;
        long group = 0;
        int digit = 0;

        for (int i = 0; i < text.length() - 2; i++) {
            char ch = text.charAt(i);
            int value = DIGITS.indexOf(ch);

            if (value >= 0) {
                digit = value;
                continue;
            }

            switch (ch) {
                case '拾':
                    group += digit * 10;
                    break;
                case '佰':
                    group += digit * 100;
                    break;
                case '仟':
                    group += digit * 1000;
                    break;
                case '万':
                    total += (group + digit) * 10_000;
                    group = 0;
                    break;
                case '亿':
                    total += (group + digit) * 100_000_000;
                    group = 0;
                    break;
            }

            digit = 0;
        }

        long amount = total + group + digit;

        if (amount < 0 || amount > MAX_AMOUNT) {
            return -1;
        }

        // 兼容两种跨分组补零写法
        if (!text.equals(toUpper(amount, true))
                && !text.equals(toUpper(amount, false))) {
            return -1;
        }

        return amount;
    }
}
