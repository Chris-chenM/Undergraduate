#include "SortingVisualizer.h"
#include <iostream>
#include <iomanip>
#include <string>
#include <cstdlib>
#include <chrono>
#include <thread>

namespace {
const int kAnimationDelayMs = 100;

void clearScreen(){
#ifdef _WIN32
	std::system("cls");
#else
	std::system("clear");
#endif
}
}

int SortingVisualizer::getCompareCount() const{
	return compareCount;
}
int SortingVisualizer::getSwapCount() const{
	return swapCount;
}	
void SortingVisualizer::print() const{
	int n=a.size();
	for(int i=0;i<n;i++){
		std::cout<<a[i];
		if(i!=n-1) std::cout<<",";
	}
	std::cout << '\n';
}

void SortingVisualizer::inputData(){
	int x;
	while(std::cin>>x){
		a.push_back(x);
	}
} 

void SortingVisualizer::bubbleSort(){
	compareCount = 0;
	swapCount = 0;
	statusLine.clear();
	bool is_change;
	int temp,n=a.size();
	for(int i=0;i<n-1;i++){
		is_change=0;
		for(int j=0;j<n-i-1;j++){
			int leftValue=a[j];
			int rightValue=a[j+1];
			bool swapped=false;
			compareCount++;
			if(a[j]>a[j+1]){
				is_change=1;
				temp=a[j+1];
				a[j+1]=a[j];
				a[j]=temp;
				swapCount++;
				swapped=true;
			}
			statusLine = "第" + std::to_string(i+1) + "轮  |  比较 a[" + std::to_string(j) + "]=" +
				std::to_string(leftValue) + " 与 a[" + std::to_string(j+1) + "]=" +
				std::to_string(rightValue) + (swapped ? "  |  发生交换" : "  |  无需交换");
			show();
		}
		if(!is_change) break;
	}
	statusLine = "排序完成";
	show();
	std::cout << "--------------------\n";
}

void SortingVisualizer::printResult() const{
	std::cout << "最终排序:\n";
	print();
	std::cout<<"compareCount="<<getCompareCount()<<'\n';
	std::cout<<"swapCount="<<getSwapCount()<<'\n';
}

void SortingVisualizer::printInitial() const {
	std::cout << "--------------------\n";
	std::cout << "初始数组：";
	print();
	std::cout << '\n';
}

void SortingVisualizer::drawArray() const{
	for(int i=0;i<static_cast<int>(a.size());i++){
		int barLength = a[i] > 0 ? a[i] : 0;
		std::cout << '[' << i << "] " << std::setw(2) << a[i] << "  " << std::string(barLength, '#') << '\n';
	}
	std::cout << '\n';
}

void SortingVisualizer::drawOutput() const {
	const std::string line(32, '=');
	std::cout << line << '\n';
	if (!statusLine.empty()) {
		std::cout << statusLine << '\n';
	}
	std::cout << "Comparisons : " << compareCount << '\n';
	std::cout << "Swaps       : " << swapCount << '\n';
	std::cout << line << '\n';
}

void SortingVisualizer::drawTitle() const {
	const std::string line(32, '=');
	std::cout << line << '\n';
	std::cout << "       Sorting Visualizer\n";
	std::cout << line << "\n\n";
}

void SortingVisualizer::draw() const {
	drawTitle();
	drawArray();
	drawOutput();
}

void SortingVisualizer::show() const {
	clearScreen();
	draw();
	std::cout.flush();
	std::this_thread::sleep_for(std::chrono::milliseconds(kAnimationDelayMs));
}
