import webview
from app import app

if __name__ == '__main__':
    webview.create_window(title='ПарсерРу — мониторинг цен', url=app, width=1440, height=900, min_size=(960, 650), resizable=True, text_select=True)
    webview.start(debug=False)
