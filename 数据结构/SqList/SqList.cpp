#include "SqList.h"
#include <string>

template<typename T>
void SqList<T>::recap(int newcap) {
	if (newcap < length) newcap = length;
	if (newcap < INITCAP) newcap = INITCAP;
	if (newcap == capacity) return;
	T* olddata = data;
	data = new T[newcap];
	for (int i = 0; i < length; i++)
		data[i] = olddata[i];
	delete[] olddata;
	capacity = newcap;
}

template<typename T>
void SqList<T>::CreateList(T a[], int n) {
	length = 0;
	for (int i = 0; i < n; i++)
		Add(a[i]);
}

template<typename T>
SqList<T>::SqList() {
	data = new T[INITCAP];
	capacity = INITCAP;
	length = 0;
}

template<typename T>
SqList<T>::SqList(const SqList<T>& s) {
	capacity = (s.capacity > INITCAP ? s.capacity : INITCAP);
	length = s.length;
	data = new T[capacity];
	for (int i = 0; i < length; i++)
		data[i] = s.data[i];
}

template<typename T>
SqList<T>& SqList<T>::operator=(const SqList<T>& s) {
	if (this == &s) return *this;
	T* newdata = new T[s.capacity];
	for (int i = 0; i < s.length; i++)
		newdata[i] = s.data[i];
	delete[] data;
	data = newdata;
	capacity = s.capacity;
	length = s.length;
	return *this;
}

template<typename T>
SqList<T>::~SqList() {
	delete[] data;
}

template<typename T>
void SqList<T>::Add(T e) {
	if (length == capacity)
		recap(capacity * 2);
	data[length] = e;
	length++;
}

template<typename T>
int SqList<T>::Getlength() const {
	return length;
}

template<typename T>
int SqList<T>::GetCapacity() const {
	return capacity;
}

template<typename T>
bool SqList<T>::GetElem(int i, T& e) const {
	if (i < 0 || i >= length) return false;
	e = data[i];
	return true;
}

template<typename T>
bool SqList<T>::SetElem(int i, T e) {
	if (i < 0 || i >= length) return false;
	data[i] = e;
	return true;
}

template<typename T>
int SqList<T>::GetNo(T e) const {
	int i = 0;
	while (i < length && !(data[i] == e))
		i++;
	if (i >= length) return -1;
	else return i;
}

template<typename T>
bool SqList<T>::Insert(int i, T e) {
	if (i < 0 || i > length) return false;
	if (length == capacity)
		recap(capacity * 2);
	for (int j = length; j > i; j--)
		data[j] = data[j - 1];
	data[i] = e;
	length++;
	return true;
}

template<typename T>
bool SqList<T>::Delete(int i) {
	if (i < 0 || i >= length) return false;
	for (int j = i; j < length - 1; j++)
		data[j] = data[j + 1];
	length--;
	if (capacity > INITCAP && length <= capacity / 4)
		recap(capacity / 2);
	return true;
}

template<typename T>
void SqList<T>::DispList() const {
	if (length == 0) {
		cout << "(空表)" << endl;
		return;
	}
	for (int i = 0; i < length; i++)
		cout << data[i] << " ";
	cout << endl;
}

template<typename T>
void SqList<T>::Clear() {
	length = 0;
	recap(INITCAP);
}

template<typename T>
void SqList<T>::Reverse() {
	int i = 0, j = length - 1;
	while (i < j) {
		T t = data[i];
		data[i] = data[j];
		data[j] = t;
		i++;
		j--;
	}
}

template<typename T>
bool SqList<T>::Deletek(int i, int k) {
	if (i < 0 || k < 0 || i + k > length) return false;
	for (int j = i + k; j < length; j++)
		data[j - k] = data[j];
	length -= k;
	if (capacity > INITCAP && length <= capacity / 4)
		recap(capacity / 2);
	return true;
}

template<typename T>
void SqList<T>::Deletexl(T x) {
	int k = 0;
	for (int i = 0; i < length; i++) {
		if (!(data[i] == x)) {
			data[k] = data[i];
			k++;
		}
	}
	length = k;
	if (capacity > INITCAP && length <= capacity / 4)
		recap(capacity / 2);
}

template<typename T>
SqList<T> SqList<T>::Merge(const SqList<T>& A, const SqList<T>& B) {
	SqList<T> C;
	int i = 0, j = 0;
	while (i < A.length && j < B.length) {
		if (A.data[i] <= B.data[j])
			C.Add(A.data[i++]);
		else
			C.Add(B.data[j++]);
	}
	while (i < A.length) C.Add(A.data[i++]);
	while (j < B.length) C.Add(B.data[j++]);
	return C;
}

template<typename T>
T SqList<T>::Middle(const SqList<T>& A, const SqList<T>& B) {
	int total = A.length + B.length;
	if (total == 0) return T();

	int target = (total + 1) / 2;
	int i = 0, j = 0, cnt = 0;
	T cur = T();
	while (i < A.length || j < B.length) {
		if (j >= B.length || (i < A.length && A.data[i] <= B.data[j]))
			cur = A.data[i++];
		else
			cur = B.data[j++];
		if (++cnt == target) return cur;
	}
	return cur;
}

template class SqList<int>;
template class SqList<double>;
template class SqList<char>;
template class SqList<string>;
