print("Simple Calculator")

a = int(input("First number: "))
b = int(input("Second number: "))

print("1.Add  2.Sub  3.Mul  4.Div")
choice = int(input("Choose option: "))

if choice == 1:
    print("Result:", a + b)
elif choice == 2:
    print("Result:", a - b)
elif choice == 3:
    print("Result:", a * b)
else:
    print("Result:", a / b) 









