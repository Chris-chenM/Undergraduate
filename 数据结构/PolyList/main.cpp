#include"PolyList.h"

int main()
{ 
	PolyList A,B,C1,C2,C3;			//建立多项式单链表对象
	A.CreateList("abc1.in");
	cout << "第1个多项式: "; A.DispPoly();
	A.Sort(); 
	cout << "排序后结果:  "; A.DispPoly();

	B.CreateList("abc2.in");
	cout << "\n第2个多项式: "; B.DispPoly();
	B.Sort(); 
	cout << "排序后结果:  "; B.DispPoly();

	C1.PolyAdd(A,B,C1);
	cout << "\n相加多项式:  "; C1.DispPoly();

	C2.PolySubstract(A, B,C2);
	cout << "\n相减多项式:  "; C2.DispPoly();

	C3.PolyMultiply(A, B,C3);
	cout << "\n相乘多项式:  "; C3.DispPoly();
	
	    cout << "插入前 C1: "; C1.DispPoly(); cout << endl;
    
    PolyNode* newNode = new PolyNode(7.5, 4); 
    C1.insertOrder(newNode);
    cout<<"插入7.5x^4后 C1: ";C1.DispPoly();
    
	cout<<"\n当x=2时A式的值:  "; cout<<A.value(2);
	return 0;
}
