# self_improvement_manager.py

import os
import shutil
import re
import time
import threading
import subprocess
import hashlib
from tkinter import messagebox

# --- 상수 정의 ---
PROGRAM_A_FILENAME = "program_a.py"
REQUIREMENTS_FILENAME = "requirements.txt"
EDITABLE_FILES = [PROGRAM_A_FILENAME, "main_ui.py"]
RESTART_EXIT_CODE = 3
RESTART_FLAG_FILENAME = ".auto_run_restart"

class SelfImprovementManager:
    def __init__(self, app):
        """
        자율 개선 로직을 관리하는 클래스.
        :param app: 메인 UI 애플리케이션 (SelfModifyingApp) 인스턴스
        """
        self.app = app
        self.auto_improvement_thread = None

    def start_improvement_thread(self):
        """개선 작업을 수행하는 별도의 스레드를 시작합니다."""
        if self.auto_improvement_thread and self.auto_improvement_thread.is_alive():
            self.app.add_log("이미 개선 프로세스가 실행 중입니다.")
            return
        self.auto_improvement_thread = threading.Thread(target=self.auto_improvement_worker, daemon=True)
        self.auto_improvement_thread.start()

    def auto_improvement_worker(self):
        """자율 개선 사이클을 반복적으로 실행하는 워커 함수."""
        while self.app.is_auto_improving:
            self.app.add_log("\n" + "="*50)
            self.app.add_log("🧠 새로운 개선 목표를 스스로 생성합니다...")
            all_files_to_manage = EDITABLE_FILES + [REQUIREMENTS_FILENAME]
            workspace_files = {fname: open(fname, 'r', encoding='utf-8').read() for fname in all_files_to_manage if os.path.exists(fname)}

            try:
                from program_a import call_gemini_for_self_improvement_goal
                new_goal = call_gemini_for_self_improvement_goal(workspace_files)
            except Exception as e:
                self.app.add_log(f"🛑 목표 생성 중 오류 발생: {e}")
                new_goal = None

            if not new_goal or not self.app.is_auto_improving:
                if self.app.is_auto_improving:
                    self.app.add_log("❗️ 목표 생성에 실패했습니다. 30초 후 재시도합니다.")
                    time.sleep(30)
                continue
            
            self.app.add_log(f"🎯 새로운 목표 설정: \"{new_goal}\"")
            self.execute_improvement_cycle(new_goal)

            if not self.app.is_auto_improving:
                break
            
            self.app.add_log(f"✅ 사이클 완료. 다음 목표 생성까지 10초 대기합니다...")
            time.sleep(10)

        self.app.add_log("🤖 자동 개선이 중지되었습니다.")
        def _update_ui():
            if self.app.root.winfo_exists():
                self.app.toggle_button.config(text="🚀 자동 개선 시작", state='normal')
        self.app.root.after(0, _update_ui)

    def execute_improvement_cycle(self, goal):
        """단일 개선 사이클 (계획 생성, 검토, 실행, 롤백)을 수행합니다."""
        restart_needed = False
        all_files_to_manage = EDITABLE_FILES + [REQUIREMENTS_FILENAME]
        try:
            self.app.add_log("📄 프로젝트 파일들을 읽어 컨텍스트를 준비합니다...")
            workspace_files = {fname: open(fname, 'r', encoding='utf-8').read() for fname in all_files_to_manage if os.path.exists(fname)}
            
            from program_a import call_gemini_for_workspace_modification, call_gemini_for_code_review
            
            max_retries = 3
            review_feedback = None
            action_plan = None
            for attempt in range(max_retries):
                if not self.app.is_auto_improving: return
                self.app.add_log(f"🛠️ 개선 계획 생성 시도 ({attempt + 1}/{max_retries})...")
                action_plan = call_gemini_for_workspace_modification(workspace_files, goal, review_feedback)
                if not action_plan:
                     self.app.add_log("🌟 Pro 모델이 작업 계획을 생성하지 못했습니다.")
                     continue
                self.app.add_log("🧐 Flash 모델이 Pro 모델의 작업 계획을 검토합니다...")
                review_result = call_gemini_for_code_review(action_plan)
                if review_result.strip().upper().startswith("APPROVE"):
                    self.app.add_log("✅ 검토 통과. 루프를 종료하고 계획을 실행합니다.")
                    break
                else:
                    review_feedback = review_result
                    self.app.add_log("⚠️ 검토 실패! AI의 계획에 문제가 발견되었습니다.")
                    self.app.add_log(f"🔬 검토 의견:\n---\n{review_feedback}\n---")
                    action_plan = None
            if not action_plan:
                self.app.add_log(f"🛑 {max_retries}번의 시도 후에도 유효한 계획을 생성하지 못했습니다. 작업을 중단합니다.")
                return

            summary, actions = self.parse_ai_response(action_plan)
            self.app.add_log(f"✨ AI 작업 요약: {summary}")
            if not actions:
                self.app.add_log("❗️ AI 응답에서 실행할 작업을 찾을 수 없습니다.")
                return

            self.app.add_log("💾 새 버전 적용 전 현재 상태를 백업합니다 (.bak)...")
            for filename in all_files_to_manage:
                 if os.path.exists(filename): shutil.copy(filename, filename + ".bak")

            for action_type, filename, content in actions:
                if filename != REQUIREMENTS_FILENAME and not self.is_valid_filename(filename):
                    self.app.add_log(f"❗️ AI가 생성한 파일 이름 '{filename}'이 유효하지 않아 해당 작업을 건너뜁니다.")
                    continue
                
                log_prefix = "파일 업데이트" if action_type == "UPDATE_FILE" else "파일 생성" if action_type == "CREATE_FILE" else "라이브러리 목록 업데이트"
                with open(filename, 'w', encoding='utf-8') as f: f.write(content or "")
                self.app.add_log(f"  - {log_prefix}: {filename}")
                
                if filename == "main_ui.py":
                    restart_needed = True
            
            if not self.install_dependencies_if_changed(goal):
                self.app.add_log("❗️ 라이브러리 설치 실패. 이전 버전으로 롤백합니다...")
                self.rollback(all_files_to_manage)
                self.install_dependencies_if_changed()
                return

            if restart_needed:
                self.app.add_log("✅ UI가 성공적으로 업데이트되었습니다. 변경사항을 적용하기 위해 시스템을 재시작합니다...")
                with open(RESTART_FLAG_FILENAME, "w") as f: f.write("true")
                self.app.exit_code = RESTART_EXIT_CODE
                self.app.root.after(100, lambda: messagebox.showinfo("UI 업데이트", "UI가 수정되었습니다. 2초 후 프로그램을 재시작합니다."))
                self.app.root.after(2000, self.app.root.quit)
            else:
                self.app.add_log("✅ 시스템 업데이트 완료.")

        except Exception as e:
            self.app.add_log(f"🛑 작업 중 심각한 오류 발생: {e}")
            self.rollback(all_files_to_manage)
            self.install_dependencies_if_changed()

    def install_dependencies_if_changed(self, goal: str = None):
        """requirements.txt 파일의 변경을 감지하고, 변경 시 라이브러리를 설치/업데이트합니다."""
        current_hash = self.get_file_hash(REQUIREMENTS_FILENAME)
        if current_hash == self.app.last_requirements_hash:
            return True
        self.app.add_log(f"🔄 '{REQUIREMENTS_FILENAME}' 변경 감지. 라이브러리를 설치합니다...")
        from program_a import call_gemini_to_fix_requirements
        for attempt in range(2):
            if not os.path.exists(REQUIREMENTS_FILENAME) or os.path.getsize(REQUIREMENTS_FILENAME) == 0:
                self.app.add_log("💡 requirements.txt 파일이 비어있어 설치를 건너뜁니다.")
                self.app.last_requirements_hash = current_hash
                return True
            try:
                subprocess.run(
                    [self.app.python_executable, "-m", "pip", "install", "-r", REQUIREMENTS_FILENAME],
                    check=True, capture_output=True, text=True, encoding='utf-8'
                )
                self.app.add_log("✅ 라이브러리 설치 완료.")
                self.app.last_requirements_hash = self.get_file_hash(REQUIREMENTS_FILENAME)
                return True
            except subprocess.CalledProcessError as e:
                self.app.add_log("❗️ 라이브러리 설치 오류 발생!")
                self.app.add_log(e.stderr)
                if attempt == 0 and goal:
                    self.app.add_log("🩺 의존성 전문의 AI에게 수정을 요청합니다...")
                    with open(REQUIREMENTS_FILENAME, 'r', encoding='utf-8') as f:
                        faulty_content = f.read()
                    corrected_content = call_gemini_to_fix_requirements(faulty_content, e.stderr, goal)
                    if corrected_content.strip() != faulty_content.strip():
                        self.app.add_log("📝 AI가 제안한 수정안으로 requirements.txt를 업데이트하고 재시도합니다.")
                        with open(REQUIREMENTS_FILENAME, 'w', encoding='utf-8') as f:
                            f.write(corrected_content)
                    else:
                        self.app.add_log("❌ AI가 수정안을 제안하지 못했습니다. 롤백을 진행합니다.")
                        return False
                else:
                    self.app.add_log("❗️ AI의 수정 후에도 설치에 실패했거나, 수정할 컨텍스트가 부족합니다.")
        return False

    def rollback(self, file_list):
        """파일 변경사항을 백업(.bak) 파일로부터 복원합니다."""
        self.app.add_log("⏪ 롤백 시작...")
        try:
            for filename in file_list:
                backup_file = filename + ".bak"
                if os.path.exists(backup_file):
                    shutil.move(backup_file, filename)
            self.app.last_requirements_hash = self.get_file_hash(REQUIREMENTS_FILENAME)
            self.app.add_log("✅ 롤백 완료.")
        except Exception as e:
            self.app.add_log(f"🛑 롤백 중 오류 발생: {e}")

    def is_valid_filename(self, filename):
        """AI가 생성한 파일 이름이 유효한지 확인합니다."""
        if not filename or not filename.strip(): return False
        invalid_chars = '<>:"/\\|?*'
        return not any(char in filename for char in invalid_chars)
        
    def parse_ai_response(self, response_text):
        """AI의 응답 텍스트를 파싱하여 요약과 실행 가능한 액션 리스트로 변환합니다."""
        actions = []
        summary_match = re.search(r'---SUMMARY_START---(.*?)---SUMMARY_END---', response_text, re.DOTALL)
        summary = summary_match.group(1).strip() if summary_match else "요약 없음"
        reqs_match = re.search(r'---REQUIREMENTS_START---(.*?)---REQUIREMENTS_END---', response_text, re.DOTALL)
        if reqs_match:
            actions.append(('UPDATE_REQUIREMENTS', REQUIREMENTS_FILENAME, reqs_match.group(1).strip()))
        update_pattern = r'---FILE_UPDATE_START:(.*?)---(.*?)---FILE_UPDATE_END:\1---'
        create_pattern = r'---FILE_CREATE_START:(.*?)---(.*?)---FILE_CREATE_END:\1---'
        for match in re.finditer(update_pattern, response_text, re.DOTALL):
            actions.append(('UPDATE_FILE', match.group(1).strip(), match.group(2).strip()))
        for match in re.finditer(create_pattern, response_text, re.DOTALL):
            actions.append(('CREATE_FILE', match.group(1).strip(), match.group(2).strip()))
        return summary, actions
        
    def get_file_hash(self, filepath):
        """파일의 SHA256 해시를 계산합니다."""
        if not os.path.exists(filepath): return None
        hasher = hashlib.sha256()
        with open(filepath, 'rb') as f: hasher.update(f.read())
        return hasher.hexdigest()