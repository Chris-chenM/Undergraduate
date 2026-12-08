#pragma once
#include <iostream>
#include <algorithm>
using namespace std;

const int INITCAP = 5;

template<typename T>
class SqList {
	//data object
private:
	T* data;
	int capacity;
	int length;

	void recap(int newcap);

	//data relation

public:
	//basic operations
	SqList();
	SqList(const SqList<T>& s);
	SqList<T>& operator=(const SqList<T>& s);
	~SqList();

	void CreateList(T a[], int n);
	void Add(T e);
	int Getlength() const;
	int GetCapacity() const;
	bool GetElem(int i, T& e) const;
	bool SetElem(int i, T e);
	int GetNo(T e) const;
	bool Insert(int i, T e);
	bool Delete(int i);
	void DispList() const;
	void Clear();

	void Reverse();
	bool Deletek(int i, int k);
	void Deletexl(T x);

	static SqList<T> Merge(const SqList<T>& A, const SqList<T>& B);
	static T Middle(const SqList<T>& A, const SqList<T>& B);
};

#include "SqList.cpp"