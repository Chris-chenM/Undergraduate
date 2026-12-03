#include <iostream>
using namespace std;

class Array {
private:
    int* data;
    int length;
    int capacity;
public:
    Array(int cap) {
        length = 0;
        capacity = cap;
        data = new int[cap];
    }

    Array(const Array& other) {
        length = other.length;
        capacity = other.capacity;
        data = new int[capacity];
        for (int i = 0; i < length; ++i)
            data[i] = other.data[i];
    }

    Array& operator=(const Array& other) {
        if (this != &other) {
            delete[] data;
            length = other.length;
            capacity = other.capacity;
            data = new int[capacity];
            for (int i = 0; i < length; ++i)
                data[i] = other.data[i];
        }
        return *this;
    }

    ~Array() {
        delete[] data;
    }

    bool Add(const int& e) {
        if (length >= capacity) return false;
        data[length++] = e;
        return true;
    }

    int getlength() const { return length; }

    int& operator[](int index) { return data[index]; }
    const int& operator[](int index) const { return data[index]; }
};

int main() {
    Array a(4);
    a.Add(1); a.Add(3); a.Add(5); a.Add(7);

    Array b(5);
    b.Add(1); b.Add(2); b.Add(4); b.Add(5); b.Add(9);

    Array c(a.getlength() + b.getlength());

    int i = 0, j = 0;
    while (i < a.getlength() && j < b.getlength()) {
        if (a[i] > b[j]) {
            c.Add(b[j]);
            j++;
        } else if (a[i] < b[j]) {
            c.Add(a[i]);
            i++;
        } else {
            i++;
            j++;
        }
    }

    while (i < a.getlength()) {
        c.Add(a[i]);
        i++;
    }
    while (j < b.getlength()) {
        c.Add(b[j]);
        j++;
    }

    for (int k = 0; k < c.getlength(); ++k)
        cout << c[k] << " ";
    cout << endl;
}
