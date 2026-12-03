/*检查括号是否匹配*/
#include <iostream>
#include <stack>
#include <string> 
using namespace std;

class Express
{
	string exp;
	string postexp;
public:
	//初始化空白,中缀exp=str，后缀postexp为空 
	Express(string str){
		exp=str;
		postexp="";
	}
	string getpostexp(){
		return postexp;
	} 
	void Trans();//convert exp to postexp
	double GetValue();//calculate answer
	bool CheckLegal();//check validity
}; 

void Express::Trans()
{
	stack <char> opor;//store the operator temperarily
	int i=0;
	char ch,e;
	
	while(i<exp.length()){
		ch=exp[i];
		
		if(ch=='('){
			opor.push(ch);
		}
		else if(ch==')'){
			while(!opor.empty()&&opor.top()!='('){
			 e=opor.top();
			 opor.pop();
			 postexp+=e;
		    }
		    opor.pop(); 
		}
		//find'+'or'-'
		else if(ch=='+'||ch=='-'){
			while(!opor.empty()&&opor.top()!='('){
				e=opor.top();
				opor.pop();
				postexp+=e;
			}
			opor.push(ch);
		}
		//find'*'or'/'
		else if(ch=='*'||ch=='/'){
			while(!opor.empty()&&opor.top()!='('&&(opor.top()=='*'||opor.top()=='/')){
				e=opor.top();
				opor.pop();
				postexp+=e;
			}
			opor.push(ch);				
		}
		//find number
		else{
			string d="";
			while(ch>='0'&&ch<='9'){
				d+=ch;
				i++;
				if(i<exp.length())ch=exp[i];
				else break;
			}
			i--;
			postexp+=d;
			postexp+="#";
		}
		i++;
		 
		}
		//when the '()' end
		while(!opor.empty()){
			e=opor.top();
			opor.pop();
			postexp+=e;		
	}
}

double Express::GetValue()
{
	stack <double>opand;
	double a,b,c,d;
	char ch;
	int i=0;
	while(i<postexp.length()){
		ch=postexp[i];
		switch(ch){
			case '+':
				a=opand.top();opand.pop();
				b=opand.top();opand.pop();
				c=a+b;
				opand.push(c);
				break;
			case '-':
				a=opand.top();opand.pop();
				b=opand.top();opand.pop();
				c=b-a;
				opand.push(c);
				break;
			case '*':
				a=opand.top();opand.pop();
				b=opand.top();opand.pop();
				c=a*b;
				opand.push(c);
				break;
			case '/':
				a=opand.top();opand.pop();
				b=opand.top();opand.pop();
				c=b/a;
				opand.push(c);
				break;
			default:
				d=0;
				while(ch>='0'&&ch<='9'){
					d=10*d+ch-'0';
					i++;
					ch=postexp[i];
				}
				opand.push(d);
				break;
		}
		i++;
	} 
	return opand.top();
}

bool Express::CheckLegal() 
{
	stack<char>brackets;
	bool needOperand=true;
	for(int i=0;i<exp.length();i++){
		char ch=exp[i];
		if(ch>='0'&&ch<='9'){
			if(!needOperand)return false;
			while(i<exp.length()&&exp[i]>='0'&&exp[i]<='9'){
				i++;
			}
			i--;
			needOperand=false;
		}
		else if(ch=='(') {
		    if(!needOperand)return false;
		    brackets.push(ch);
		    needOperand = true;
		}
		else if(ch==')') {
		    if(needOperand)return false;
		    if(brackets.empty())return false;
		    brackets.pop();
		    needOperand = false;
		}
		else if(ch=='+'||ch =='-'||ch=='*'||ch =='/'){
			if(needOperand)return false;
			needOperand = true;
		}
		else{
			return false;
		}
	}
	if(needOperand||!brackets.empty()){
		return false;
	}
	return true;
}
	
	
int main() {
    string str = "(56-20)/(4+2)";
    string str1 = "56+";
    string str2 = "+34";

    Express obj(str);
    Express obj1(str1);
    Express obj2(str2);

    cout << "中缀表达式：" << str << endl;

    if (!obj.CheckLegal()) {
        cout << "str"<<"表达式不合法！" << endl;
    }else{
    	cout<<"str"<<"表达合法"<<endl; 
	}
    if (!obj1.CheckLegal()) {
        cout << "str1"<<"表达式不合法！" << endl;
    }else{
    	cout<<"str1"<<"表达合法"<<endl; 
	}
    if (!obj2.CheckLegal()) {
        cout << "str2"<<"表达式不合法！" << endl;
    }else{
    	cout<<"str2"<<"表达合法"<<endl; 
	}

    cout << "中缀转后缀" << endl;
    obj.Trans();

    cout << "后缀表达式："
         << obj.getpostexp() << endl;

    cout << "求后缀表达式值" << endl;
    cout << "求值结果："
         << obj.GetValue() << endl;

    return 0;
}








 
