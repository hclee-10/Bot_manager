import tkinter as tk

def main():
    root = tk.Tk()
    root.title('코드에 기능이 추가가 안된건지 런 봇이 이전 버전을 여는건지 체크해바')
    root.geometry('900x650')
    label = tk.Label(root, text='AI 후보 앱 화면', font=('맑은 고딕', 18, 'bold'))
    label.pack(pady=30)
    root.mainloop()

if __name__ == '__main__':
    main()
