import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Scanner;

public class NumberEnglish {
    private static final String[] SMALL = {
        "zero", "one", "two", "three", "four", "five", "six",
        "seven", "eight", "nine", "ten", "eleven", "twelve",
        "thirteen", "fourteen", "fifteen", "sixteen",
        "seventeen", "eighteen", "nineteen"
    };
    private static final String[] TENS = {
        "", "", "twenty", "thirty", "forty", "fifty",
        "sixty", "seventy", "eighty", "ninety"
    };
    private static final Map<String, Integer> VALUES =
        new HashMap<>();
    static {
        for (int i = 0; i < SMALL.length; i++) {
            VALUES.put(SMALL[i], i);
        }
        for (int i = 2; i < TENS.length; i++) {
            VALUES.put(TENS[i], i * 10);
        }
    }

    public static String numberToEnglish(int n) {
        if (n < 0 || n > 9999) {
            throw bad("Range must be 0..9999");
        }
        if (n < 20) return SMALL[n];
        if (n < 100) {
            return TENS[n / 10] + (n % 10 == 0
                ? "" : "-" + SMALL[n % 10]);
        }
        int scale = n < 1000 ? 100 : 1000;
        String head = SMALL[n / scale]
            + (scale == 100 ? " hundred" : " thousand");
        int rest = n % scale;
        if (rest == 0) return head;
        String link = rest < 100 ? " and " : " ";
        return head + link + numberToEnglish(rest);
    }
    private static IllegalArgumentException bad(String message) {
        return new IllegalArgumentException(message);
    }

    private static int value(String word) {
        Integer n = VALUES.get(word);
        if (n == null) throw bad("Unknown word: " + word);
        return n;
    }

    private static String normalize(String raw) {
        if (raw == null) throw bad("Input must not be null");
        String s = raw.trim().toLowerCase(Locale.ROOT);
        if (s.isEmpty()) throw bad("Input is empty");
        if (!s.matches("[a-z\\s-]+")) {
            throw bad("Use English letters, spaces and hyphens");
        }
        // A hyphen may join only a tens word and a unit word.
        for (String token : s.split("\\s+")) {
            if (token.contains("-")) {
                String[] pair = token.split("-", -1);
                if (pair.length != 2) throw bad("Bad hyphen");
                int a = value(pair[0]);
                int b = value(pair[1]);
                if (a < 20 || a % 10 != 0 || b < 1 || b > 9) {
                    throw bad("Bad hyphen");
                }
            }
        }
        return s.replace('-', ' ').replaceAll("\\s+", " ");
    }

    private static int under100(String[] w, int from, int to) {
        int size = to - from;
        if (size == 1) {
            int a = value(w[from]);
            if (a >= 1 && a <= 90) return a;
        } else if (size == 2) {
            int a = value(w[from]);
            int b = value(w[from + 1]);
            if (a >= 20 && a % 10 == 0 && b >= 1 && b <= 9) {
                return a + b;
            }
        }
        throw bad("Expected a number from one to ninety-nine");
    }
    private static int under1000(String[] w, int from, int to) {
        if (to - from >= 2 && "hundred".equals(w[from + 1])) {
            int a = value(w[from]);
            if (a < 1 || a > 9) throw bad("Bad hundred prefix");
            int next = from + 2;
            if (next == to) return a * 100;
            if ("and".equals(w[next])) next++;
            return a * 100 + under100(w, next, to);
        }
        return under100(w, from, to);
    }

    public static int englishToNumber(String raw) {
        String s = normalize(raw);
        if ("zero".equals(s)) return 0;
        String[] w = s.split(" ");
        int thousandAt = -1;
        for (int i = 0; i < w.length; i++) {
            if ("thousand".equals(w[i])) {
                if (thousandAt != -1) throw bad("Repeated thousand");
                thousandAt = i;
            }
        }
        if (thousandAt == -1) return under1000(w, 0, w.length);
        if (thousandAt != 1) throw bad("Bad thousand prefix");
        int a = value(w[0]);
        if (a < 1 || a > 9) throw bad("Bad thousand prefix");
        if (w.length == 2) return a * 1000;
        int from = 2;
        boolean hasAnd = "and".equals(w[from]);
        if (hasAnd) from++;
        int rest = under1000(w, from, w.length);
        if (hasAnd && rest >= 100) {
            throw bad("After thousand, and needs a tail below 100");
        }
        return a * 1000 + rest;
    }
    public static String convert(String raw) {
        if (raw == null) throw bad("Input must not be null");
        String s = raw.trim();
        if (s.isEmpty()) throw bad("Input is empty");
        if (s.matches("[0-9]+")) {
            // Remove leading zeros before checking the digit count.
            s = s.replaceFirst("^0+(?!$)", "");
            if (s.length() > 4) throw bad("Range must be 0..9999");
            int n = Integer.parseInt(s);
            return numberToEnglish(n);
        }
        return Integer.toString(englishToNumber(s));
    }

    public static void main(String[] args) {
        try (Scanner sc = new Scanner(System.in)) {
            System.out.println("Enter 0..9999 or English; q to quit.");
            while (sc.hasNextLine()) {
                String input = sc.nextLine();
                if ("q".equalsIgnoreCase(input.trim())) break;
                try {
                    System.out.println(convert(input));
                } catch (IllegalArgumentException e) {
                    System.out.println("Invalid input: " + e.getMessage());
                }
            }
        }
    }
}
