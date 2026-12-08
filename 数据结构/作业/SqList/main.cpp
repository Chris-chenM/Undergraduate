#include "SqList.h"
#include <string>

static int passed = 0, failed = 0;

#define CHECK(cond, msg)                                                   \
	do {                                                                   \
		if (cond) { ++passed; cout << "  [通过] " << msg << endl; }         \
		else {                                                             \
			++failed;                                                      \
			cout << "  [失败] " << msg                                     \
			     << "   <main.cpp:" << __LINE__ << ">" << endl;            \
		}                                                                  \
	} while (0)

void test1() {
	cout << "\n===== 1. 构造 / 建表 / 追加 / 求长 / 输出 =====" << endl;
	SqList<int> L;
	CHECK(L.Getlength() == 0, "默认构造得到空表");
	CHECK(L.GetCapacity() == INITCAP, "初始容量为 INITCAP");
	cout << "  空表输出："; L.DispList();

	L.Add(10); L.Add(20); L.Add(30);
	CHECK(L.Getlength() == 3, "Add 三次后表长为 3");
	cout << "  当前表："; L.DispList();

	int a[] = { 1, 2, 3, 4, 5, 6, 7 };
	L.CreateList(a, 7);
	CHECK(L.Getlength() == 7, "CreateList 后表长为 7");
	CHECK(L.GetCapacity() >= 7, "元素超过初始容量后自动扩容");
	CHECK(L.GetCapacity() <= 20, "容量按 2 倍增长，不多占空间");
	cout << "  当前表："; L.DispList();

	L.Clear();
	CHECK(L.Getlength() == 0 && L.GetCapacity() == INITCAP, "Clear 后回到空表");
}

void test2() {
	cout << "\n===== 2. 取值 / 改值 / 按值查找 =====" << endl;
	int a[] = { 4, 1, 7, 3, 9 };
	SqList<int> L; L.CreateList(a, 5);

	int e = 0;
	CHECK(L.GetElem(0, e) && e == 4, "GetElem(0) 取到首元素 4");
	CHECK(L.GetElem(4, e) && e == 9, "GetElem(4) 取到末元素 9");
	CHECK(!L.GetElem(-1, e), "GetElem(-1) 越界返回 false");
	CHECK(!L.GetElem(5, e), "GetElem(5) 越界返回 false");
	e = 123;
	L.GetElem(99, e);
	CHECK(e == 123, "越界取值不修改传入变量 e");

	CHECK(L.SetElem(1, 100), "SetElem(1,100) 成功");
	CHECK(L.GetElem(1, e) && e == 100, "改值后第 1 个元素为 100");
	CHECK(!L.SetElem(5, 0), "SetElem 越界返回 false");

	CHECK(L.GetNo(7) == 2, "GetNo(7) = 2");
	CHECK(L.GetNo(9) == 4, "GetNo(9) = 4");
	CHECK(L.GetNo(100) == 1, "改值后按新值查找成功");
	CHECK(L.GetNo(55) == -1, "查找不存在的值返回 -1");
}

void test3() {
	cout << "\n===== 3. 插入 / 删除 =====" << endl;
	int a[] = { 2, 4, 6, 8 };
	SqList<int> L; L.CreateList(a, 4);

	CHECK(L.Insert(0, 0), "表头插入 0");
	CHECK(L.Insert(5, 10), "表尾插入 10（i == length）");
	CHECK(L.Insert(3, 5), "中间插入 5");
	cout << "  插入后："; L.DispList();
	CHECK(L.Getlength() == 7, "插入后表长为 7");

	int e;
	CHECK(L.GetElem(0, e) && e == 0, "首元素为 0");
	CHECK(L.GetElem(3, e) && e == 5, "第 3 个元素为 5");
	CHECK(L.GetElem(6, e) && e == 10, "末元素为 10");

	CHECK(!L.Insert(-1, 1), "Insert(-1) 非法");
	CHECK(!L.Insert(8, 1), "Insert(8) 越界（合法范围 0..7）");

	CHECK(L.Delete(3), "删除第 3 个元素");
	CHECK(L.GetNo(5) == -1, "删除后找不到 5");
	CHECK(L.Getlength() == 6, "删除后表长为 6");
	CHECK(L.Delete(0), "删除表头");
	CHECK(L.Delete(L.Getlength() - 1), "删除表尾");
	CHECK(!L.Delete(-1) && !L.Delete(100), "Delete 越界返回 false");
	cout << "  删除后："; L.DispList();
}

void test4() {
	cout << "\n===== 4. 拷贝构造 / 赋值（深拷贝）=====" << endl;
	int a[] = { 1, 2, 3 };
	SqList<int> A; A.CreateList(a, 3);

	SqList<int> B(A);
	CHECK(B.Getlength() == 3, "拷贝构造：表长相同");
	int e;
	CHECK(B.GetElem(0, e) && e == 1, "拷贝构造：元素相同");

	B.SetElem(0, 99);
	B.Add(4);
	CHECK(A.Getlength() == 3, "修改副本不影响原表长度");
	CHECK(A.GetElem(0, e) && e == 1, "修改副本不影响原表元素");

	SqList<int> C;
	C = A;
	CHECK(C.Getlength() == 3, "赋值：表长相同");
	C.SetElem(0, 77);
	CHECK(A.GetElem(0, e) && e == 1, "赋值后两表互不影响");

	SqList<int>* p = &A;
	A = *p;
	CHECK(A.Getlength() == 3 && A.GetElem(0, e) && e == 1, "自赋值后表不变");
}

void test5() {
	cout << "\n===== 5. 就地逆置 =====" << endl;
	int a[] = { 1, 2, 3, 4, 5 };
	SqList<int> L; L.CreateList(a, 5);
	L.Reverse();
	cout << "  奇数个元素逆置后："; L.DispList();
	int e;
	CHECK(L.GetElem(0, e) && e == 5, "逆置后首元素为 5");
	CHECK(L.GetElem(2, e) && e == 3, "逆置后中间元素仍为 3");
	CHECK(L.GetElem(4, e) && e == 1, "逆置后末元素为 1");

	int b[] = { 1, 2, 3, 4 };
	SqList<int> M; M.CreateList(b, 4);
	M.Reverse();
	cout << "  偶数个元素逆置后："; M.DispList();
	CHECK(M.GetElem(0, e) && e == 4 && M.GetElem(3, e) && e == 1, "偶数个元素逆置正确");

	SqList<int> N;
	N.Reverse();
	CHECK(N.Getlength() == 0, "空表逆置不崩溃");
}

void test6() {
	cout << "\n===== 6. 删除 k 个元素 / 删除所有值为 x 的元素 =====" << endl;
	int a[] = { 1, 2, 3, 4, 5, 6, 7 };
	SqList<int> L; L.CreateList(a, 7);

	CHECK(L.Deletek(2, 3), "从第 2 个元素起删除 3 个（3、4、5）");
	cout << "  删除后："; L.DispList();
	CHECK(L.Getlength() == 4, "表长变为 4");
	int e;
	CHECK(L.GetElem(2, e) && e == 6, "剩余元素为 1 2 6 7");
	CHECK(!L.Deletek(3, 5), "i + k 越界返回 false");
	CHECK(!L.Deletek(-1, 1), "i 为负返回 false");
	CHECK(L.Deletek(1, 0), "k = 0 时合法且表不变");
	CHECK(L.Getlength() == 4, "k = 0 时表长不变");

	int b[] = { 2, 3, 2, 5, 2 };
	SqList<int> M; M.CreateList(b, 5);
	M.Deletexl(2);
	cout << "  删除所有 2 后："; M.DispList();
	CHECK(M.Getlength() == 2, "删除所有 2 后表长为 2");
	CHECK(M.GetNo(2) == -1, "表中已不存在 2");
	CHECK(M.GetNo(3) == 0 && M.GetNo(5) == 1, "剩余元素为 3 5，顺序不变");
	M.Deletexl(100);
	CHECK(M.Getlength() == 2, "删除不存在的值不影响表");

	int c[] = { 9, 9, 9 };
	SqList<int> N; N.CreateList(c, 3);
	N.Deletexl(9);
	CHECK(N.Getlength() == 0, "删除全部元素后表为空");
}

void test7() {
	cout << "\n===== 7. 归并两个有序表 / 求中位数 =====" << endl;
	int a[] = { 1, 3, 5, 7 };
	int b[] = { 2, 4, 6, 8 };
	SqList<int> A, B;
	A.CreateList(a, 4);
	B.CreateList(b, 4);

	SqList<int> C = SqList<int>::Merge(A, B);
	cout << "  归并结果："; C.DispList();
	CHECK(C.Getlength() == 8, "归并后表长为 8");
	CHECK(C.GetNo(1) == 0 && C.GetNo(8) == 7, "归并结果首尾正确");
	int prev, cur;
	bool ordered = true;
	C.GetElem(0, prev);
	for (int i = 1; i < C.Getlength(); i++) {
		C.GetElem(i, cur);
		if (cur < prev) ordered = false;
		prev = cur;
	}
	CHECK(ordered, "归并结果递增有序");
	CHECK(A.Getlength() == 4 && B.Getlength() == 4, "归并不改变原表 A、B");

	CHECK(SqList<int>::Middle(A, B) == 4, "{1,3,5,7} 与 {2,4,6,8} 的中位数为 4");

	int c[] = { 1, 2 }, d[] = { 3, 4 };
	SqList<int> E, F;
	E.CreateList(c, 2); F.CreateList(d, 2);
	CHECK(SqList<int>::Middle(E, F) == 2, "{1,2} 与 {3,4} 的中位数为 2");

	int g[] = { 1, 2, 7, 9 };
	int h[] = { 3, 4, 5, 8 };
	SqList<int> G, H;
	G.CreateList(g, 4); H.CreateList(h, 4);
	CHECK(SqList<int>::Middle(G, H) == 4, "{1,2,7,9} 与 {3,4,5,8} 的中位数为 4");

	SqList<int> X, Y;
	CHECK(SqList<int>::Middle(X, Y) == 0, "两个空表返回默认值 T()");
}

void test8() {
	cout << "\n===== 8. 动态扩容与缩容 =====" << endl;
	SqList<int> L;
	for (int i = 0; i < 100; i++)
		L.Add(i);
	CHECK(L.Getlength() == 100, "连续追加 100 个元素，表长为 100");
	CHECK(L.GetCapacity() >= 100, "容量自动增长到 100 以上");
	int e;
	bool ok = true;
	for (int i = 0; i < 100; i++) {
		L.GetElem(i, e);
		if (e != i) ok = false;
	}
	CHECK(ok, "扩容后全部元素内容正确（无丢失）");
	cout << "  追加 100 个元素后容量为 " << L.GetCapacity() << endl;

	while (L.Getlength() > 2)
		L.Delete(L.Getlength() - 1);
	CHECK(L.Getlength() == 2, "删除到只剩 2 个元素");
	CHECK(L.GetCapacity() >= L.Getlength(), "缩容后容量不小于元素个数");
	CHECK(L.GetCapacity() >= INITCAP, "容量最多缩到 INITCAP，不会无限缩小");
	CHECK(L.GetElem(0, e) && e == 0 && L.GetElem(1, e) && e == 1, "缩容后剩余元素正确");
	cout << "  删除到 2 个元素后容量为 " << L.GetCapacity() << endl;
}

void test9() {
	cout << "\n===== 9. 模板对 string 同样适用 =====" << endl;
	string a[] = { "apple", "banana", "cherry" };
	SqList<string> L;
	L.CreateList(a, 3);
	L.Insert(1, "avocado");
	cout << "  当前表："; L.DispList();
	CHECK(L.Getlength() == 4, "string 顺序表表长为 4");
	CHECK(L.GetNo("cherry") == 3, "按值查找 cherry 得下标 3");
	CHECK(L.GetNo("durian") == -1, "查找不存在的字符串返回 -1");

	L.Deletexl("banana");
	CHECK(L.GetNo("banana") == -1, "删除所有 banana 成功");
	CHECK(L.Getlength() == 3, "删除后表长为 3");

	L.Reverse();
	cout << "  逆置后："; L.DispList();
	string e;
	CHECK(L.GetElem(0, e) && e == "cherry", "string 表逆置正确");
}

void test10() {
	cout << "\n===== 10. 边界情况 =====" << endl;
	SqList<int> L;
	int e;
	CHECK(!L.GetElem(0, e), "空表取值返回 false");
	CHECK(!L.Delete(0), "空表删除返回 false");
	CHECK(L.GetNo(1) == -1, "空表查找返回 -1");
	CHECK(L.Insert(0, 42) && L.Getlength() == 1, "空表可在 0 号位插入");
	CHECK(L.Delete(0) && L.Getlength() == 0, "再删除又变回空表");

	int a[] = { 5 };
	SqList<int> M; M.CreateList(a, 1);
	CHECK(M.Getlength() == 1 && M.GetElem(0, e) && e == 5, "单元素表正常");
	CHECK(M.GetNo(5) == 0 && M.GetNo(6) == -1, "单元素表查找正确");
	CHECK(M.Delete(0) && M.Getlength() == 0, "删除唯一元素后为空表");
	CHECK(SqList<int>::Middle(M, M) == 0, "空表求中位数返回默认值");

	double d[] = { 1.5, 2.5, 3.5 };
	SqList<double> D; D.CreateList(d, 3);
	double x;
	CHECK(D.GetElem(1, x) && x == 2.5, "double 类型顺序表正常");
}

int main() {
	cout << "********** 顺序表 SqList 测试程序 **********" << endl;

	test1();
	test2();
	test3();
	test4();
	test5();
	test6();
	test7();
	test8();
	test9();
	test10();

	cout << "\n********** 测试结束：通过 " << passed
	     << " 项，失败 " << failed << " 项 **********" << endl;
	return failed == 0 ? 0 : 1;
}
