import threading
import subprocess
import sys
import os
import time
import webbrowser

def run_watcher():
    """백그라운드 스레드에서 main_watcher 실행"""
    import pythoncom
    pythoncom.CoInitialize()
    
    # main_watcher의 메인 로직을 직접 실행
    import psutil
    import win32com.client
    from watchdog.observers import Observer
    import main_watcher

    # zombie word 정리
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            if proc.info['name'] == "WINWORD.EXE":
                proc.kill()
        except:
            pass

    path_to_watch = os.path.join(os.path.expanduser("~"), "Downloads")

    if not os.path.exists(path_to_watch):
        return

    event_handler = main_watcher.DebugHandler()
    observer = Observer()
    observer.schedule(event_handler, path_to_watch, recursive=False)
    observer.start()
    try:
        while True:
            time.sleep(1)
    except:
        observer.stop()
    observer.join()

def run_streamlit():
    """streamlit을 서브프로세스로 실행"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    app_path = os.path.join(script_dir, "app.py")

    subprocess.run([
        sys.executable, "-m", "streamlit", "run", app_path,
        "--server.headless", "true",
        "--server.port", "8501",
        "--browser.gatherUsageStats", "false",
    ])

if __name__ == "__main__":
    # 라이브러리 설치 확인
    try:
        import streamlit
        import watchdog
        import psutil
        import win32com
        import PyPDF2
        import playwright
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install",
                        "streamlit", "PyPDF2", "playwright",
                        "watchdog", "psutil", "pywin32"], check=True)
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)

    # watcher를 백그라운드 스레드로 시작
    watcher_thread = threading.Thread(target=run_watcher, daemon=True)
    watcher_thread.start()

    # 브라우저 자동 오픈 (streamlit 뜰 때까지 잠깐 대기)
    def open_browser():
        time.sleep(3)
        webbrowser.open("http://localhost:8501")

    browser_thread = threading.Thread(target=open_browser, daemon=True)
    browser_thread.start()

    # streamlit 실행 (메인 스레드)
    run_streamlit()
