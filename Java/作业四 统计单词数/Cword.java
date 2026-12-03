import java.util.Scanner;

public class Cword {
    public static void main(String[] args) {
        Scanner scan = new Scanner(System.in);

        String s = scan.nextLine();
        String[] word = s.split("\\s+");

        int w = 0, or = 0, n = 0;

        w = Wordw(word);
        or = Wordor(word);
        n = Wordnum3(word);

        System.out.println("w=" + w + ",or=" + or + ",three words=" + n);
    }

    static int Wordw(String[] w) {
        int count = 0;

        for (int i = 0; i < w.length; i++) {
            if (w[i].length() > 0 &&
                (w[i].charAt(0) == 'w' || w[i].charAt(0) == 'W')) {
                count++;
            }
        }

        return count;
    }

    static int Wordor(String[] w) {
        int count = 0;

        for (int i = 0; i < w.length; i++) {
            if (w[i].toLowerCase().contains("or")) {
                count++;
            }
        }

        return count;
    }

    static int Wordnum3(String[] w) {
        int count = 0;

        for (int i = 0; i < w.length; i++) {
            if (w[i].length() == 3) {
                count++;
            }
        }

        return count;
    }
}
