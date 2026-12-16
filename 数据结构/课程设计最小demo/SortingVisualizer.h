#pragma once

#include <vector> 

class SortingVisualizer{
	private:
		std::vector<int> a;
		int compareCount=0;
		int swapCount=0; 
	public:
		void inputData();
		void print() const;
		int getCompareCount() const;
		int getSwapCount() const;
		void bubbleSort();	
		void printInitial() const;
		void printResult() const;	
};
