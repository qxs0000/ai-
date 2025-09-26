# main_ui.py

import tkinter as tk
from tkinter import scrolledtext, messagebox, simpledialog
import threading
import subprocess
import os
import sys
import hashlib
import shutil
import re
from logger_config import logger

PROGRAM_A_FILENAME = "program_a.py"
REQUIREMENTS_FILENAME = "requirements.txt"
EDITABLE_FILES = [PROGRAM_A_FILENAME, "main_ui.py"]
RESTART_EXIT_CODE = 3
CONFIG_FILENAME = ".agent_config" # [핵심 추가] 설정 파일 이름 정의

class SelfModifyingApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Autonomous AI Developer Agent (v9.1 - Config Saved)")
        self.exit_code = 0
        self.root.geometry("850x650")
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        self.auto_mode_active = False
        self.auto_mode_thread = None

        self.log_area = scrolledtext.ScrolledText(root, wrap=tk.WORD, state='disabled', font=("Consolas", 10), bg="#1e1e1e", fg="#d4d4d4")
        self.log_area.pack(padx=10, pady=10, expand=True, fill='both')
        
        input_frame = tk.Frame(root)
        input_frame.pack(padx=10, pady=5, fill='x', side=tk.BOTTOM)
        
        self.input_label = tk.Label(input_frame, text="개선 목표:", font=("Helvetica", 11))
        self.input_label.pack(side=tk.LEFT, padx=(0, 5))
        
        self.goal_entry = tk.Entry(input_frame, font=("Helvetica", 11))
        self.goal_entry.pack(side=tk.LEFT, expand=True, fill='x')
        self.goal_entry.bind("<Return>", self.start_improvement_event)
        
        button_frame = tk.Frame(input_frame)
        button_frame.pack(side=tk.LEFT)
        
        self.run_button = tk.Button(button_frame, text="🚀 수동 실행", command=self.start_improvement_event, font=("Helvetica", 10, "bold"))
        self.run_button.pack(side=tk.LEFT, padx=5)
        
        self.auto_mode_button = tk.Button(button_frame, text="🤖 자동 개선 시작", command=self.toggle_auto_mode, font=("Helvetica", 10))
        self.auto_mode_button.pack(side=tk.LEFT)

        self.user_approval_var = tk.BooleanVar(value=True)
        self.approval_check = tk.Checkbutton(button_frame, text="단계별 사용자 확인", variable=self.user_approval_var)
        self.approval_check.pack(side=tk.LEFT, padx=5)

        self.python_executable = None
        self.last_requirements_hash = None
        self.root.after(100, self.initial_setup)

    def initial_setup(self):
        """[핵심 변경] 설정 파일에서 가상 환경 경로를 읽고, 없으면 사용자에게 물어본 뒤 저장합니다."""
        venv_path = None
        # 1. 설정 파일 읽기 시도
        if os.path.exists(CONFIG_FILENAME):
            with open(CONFIG_FILENAME, 'r', encoding='utf-8') as f:
                venv_path = f.read().strip()
            
            # 읽어온 경로가 유효한지 간단히 확인
            if not venv_path or not os.path.exists(self.get_python_executable(venv_path)):
                logger.warning(f"설정 파일({CONFIG_FILENAME})에 저장된 경로 '{venv_path}'가 유효하지 않습니다.")
                venv_path = None # 경로를 무효화하여 다시 물어보도록 함

        # 2. 유효한 경로가 없으면 사용자에게 물어봄
        if not venv_path:
            venv_path = simpledialog.askstring("가상 환경 설정", "사용할 가상 환경 경로를 입력하세요:", initialvalue="./.venv")
            if not venv_path:
                self.add_log("🛑 가상 환경 경로가 입력되지 않아 종료합니다.")
                self.on_closing()
                return
            
            # 3. 새로 입력받은 경로를 설정 파일에 저장
            try:
                with open(CONFIG_FILENAME, 'w', encoding='utf-8') as f:
                    f.write(venv_path)
                logger.info(f"💾 가상 환경 경로 '{venv_path}'를 '{CONFIG_FILENAME}'에 저장했습니다.")
            except IOError as e:
                logger.error(f"❗️ 설정 파일 저장에 실패했습니다: {e}")

        # --- 이후 로직은 동일 ---
        self.python_executable = self.get_python_executable(venv_path)
        if not self.python_executable:
            messagebox.showerror("오류", f"'{venv_path}'에서 파이썬 실행 파일을 찾을 수 없습니다.")
            self.on_closing()
            return
            
        self.add_log(f"✅ 가상 환경 확인: {self.python_executable}")
        if not os.path.exists(REQUIREMENTS_FILENAME):
            open(REQUIREMENTS_FILENAME, 'w').close()
        self.last_requirements_hash = self.get_file_hash(REQUIREMENTS_FILENAME)
        self.install_dependencies_if_changed()
        self.add_log("✅ 초기 설정 완료.")

    # ... (나머지 모든 함수는 이전 버전과 동일합니다) ...
    def on_closing(self, restart=False):
        self.auto_mode_active = False
        if restart:
            if not self.user_approval_var.get():
                logger.info("자율 재시작 신호를 보냅니다...")
            else:
                messagebox.showinfo("시스템 재시작", "UI가 수정되었습니다. 창을 닫고 시스템을 재시작합니다.")
            self.root.destroy()
            sys.exit(RESTART_EXIT_CODE)
        else:
            self.exit_code = 0
            self.root.destroy()

    def toggle_auto_mode(self):
        if not self.auto_mode_active:
            self.auto_mode_active = True
            self.auto_mode_button.config(text="⏹️ 자동 개선 중지")
            self.run_button.config(text="👍 목표 승인 및 실행")
            logger.info("--- 🤖 자동 개선 모드 시작됨 ---")
            self._set_ui_for_auto_mode(is_waiting_for_goal=True)
            self.auto_mode_thread = threading.Thread(target=self._auto_mode_loop, daemon=True)
            self.auto_mode_thread.start()
        else:
            self.auto_mode_active = False
            self.auto_mode_button.config(text="🤖 자동 개선 시작")
            self.run_button.config(text="🚀 수동 실행")
            logger.info("--- ⏹️ 자동 개선 모드 중지됨 ---")
            self._enable_ui_components()

    def _auto_mode_loop(self):
        from program_a import call_gemini_for_self_improvement_goal
        
        while self.auto_mode_active:
            logger.info("🧠 AI가 다음 개선 목표를 생성합니다...")
            self.root.after(0, self._set_ui_for_auto_mode, True)
            
            workspace_files = {fname: open(fname, 'r', encoding='utf-8').read() for fname in EDITABLE_FILES + [REQUIREMENTS_FILENAME] if os.path.exists(fname)}
            next_goal = call_gemini_for_self_improvement_goal(workspace_files)

            if not self.auto_mode_active: break
            
            if next_goal:
                logger.info(f"🎯 제안된 다음 목표: {next_goal}")
                if self.user_approval_var.get():
                    self.root.after(0, self.propose_goal_to_user, next_goal)
                    return
                else:
                    self.add_log(f"🎯 AI가 다음 목표를 자동으로 실행합니다: {next_goal}")
                    threading.Thread(target=self.improvement_worker, args=(next_goal, True), daemon=True).start()
                    return
            else:
                logger.error("❗️ 다음 목표를 생성하지 못했습니다. 자동 개선 모드를 중지합니다.")
                self.root.after(0, self.toggle_auto_mode)
                return

    def propose_goal_to_user(self, goal):
        self._enable_ui_components()
        self.goal_entry.delete(0, tk.END)
        self.goal_entry.insert(0, goal)
        logger.info("👆 제안된 목표를 수정하거나 그대로 '목표 승인 및 실행' 버튼을 눌러주세요.")

    def _set_ui_for_auto_mode(self, is_waiting_for_goal):
        if is_waiting_for_goal:
            self.goal_entry.delete(0, tk.END)
            self.goal_entry.insert(0, "AI가 다음 목표를 생각 중입니다...")
        self.run_button.config(state='disabled')
        self.goal_entry.config(state='disabled')
        self.approval_check.config(state='disabled')
        
    def improvement_worker(self, goal, is_auto_cycle=False):
        restart_needed = False
        all_files_to_manage = EDITABLE_FILES + [REQUIREMENTS_FILENAME]
        try:
            from program_a import call_gemini_for_workspace_modification, call_gemini_for_code_review
            max_retries = 3
            review_feedback = None
            action_plan = None
            for attempt in range(max_retries):
                if not self.auto_mode_active and is_auto_cycle: return
                if review_feedback:
                    self.add_log(f"🤔 AI가 피드백을 반영하여 계획을 수정합니다 (시도 {attempt + 1}/{max_retries})...")
                else:
                    self.add_log(f"🛠️ 개선 계획 생성 시도 ({attempt + 1}/{max_retries})...")
                workspace_files = {fname: open(fname, 'r', encoding='utf-8').read() for fname in all_files_to_manage if os.path.exists(fname)}
                action_plan = call_gemini_for_workspace_modification(workspace_files, goal, review_feedback)
                if not action_plan:
                    self.add_log("🌟 Pro 모델이 작업 계획을 생성하지 못했습니다.")
                    review_feedback = "계획을 생성하지 못했습니다. 목표를 더 명확하게 이해하고 다시 시도하세요."
                    continue
                self.add_log("🧐 Flash 모델이 Pro 모델의 작업 계획을 검토합니다...")
                review_result = call_gemini_for_code_review(action_plan)
                if review_result.strip().upper().startswith("APPROVE"):
                    self.add_log("✅ 검토 통과. 계획 실행을 계속합니다.")
                    break
                else:
                    review_feedback = review_result
                    self.add_log(f"⚠️ 검토 실패! AI의 계획에 문제가 발견되었습니다.\n🔬 검토 의견:\n---\n{review_feedback}\n---")
                    action_plan = None
            if not action_plan:
                self.add_log(f"🛑 {max_retries}번의 시도 후에도 유효한 계획을 생성하지 못했습니다.")
                return

            summary, actions = self.parse_ai_response(action_plan)
            self.add_log(f"✨ AI 작업 요약: {summary}")
            if not actions: return

            self.add_log("💾 새 버전 적용 전 현재 상태를 백업합니다 (.bak)...")
            for filename in all_files_to_manage:
                 if os.path.exists(filename): shutil.copy(filename, filename + ".bak")

            for action_type, filename, content in actions:
                try:
                    dir_name = os.path.dirname(filename)
                    if dir_name and not os.path.exists(dir_name):
                        os.makedirs(dir_name)
                        self.add_log(f"  - 디렉터리 생성: {dir_name}")
                    log_prefix = "파일 업데이트" if action_type == "UPDATE_FILE" else "파일 생성" if action_type == "CREATE_FILE" else "라이브러리 목록 업데이트"
                    with open(filename, 'w', encoding='utf-8') as f: f.write(content or "")
                    self.add_log(f"  - {log_prefix}: {filename}")
                    if filename == "main_ui.py":
                        restart_needed = True
                except (IOError, OSError) as e:
                    self.add_log(f"❗️ 파일 작업 중 오류 발생: {e}")
                    review_feedback = f"파일 시스템 오류가 발생했습니다: {e}. 파일 경로 '{filename}'가 올바른지 확인하고, 필요하다면 디렉터리를 먼저 생성하는 액션을 추가하세요."
                    self.rollback(all_files_to_manage)
                    threading.Thread(target=self.improvement_worker, args=(goal, is_auto_cycle), daemon=True).start()
                    return

            if not self.install_dependencies_if_changed(goal):
                self.add_log("❗️ 라이브러리 설치 실패. 이전 버전으로 롤백합니다...")
                self.rollback(all_files_to_manage)
                self.install_dependencies_if_changed()
                return

            if restart_needed:
                self.add_log("✅ UI가 성공적으로 업데이트되었습니다. 재시작 신호를 보냅니다...")
                self.on_closing(restart=True)
            else:
                self.add_log("✅ 시스템 업데이트 완료.")
                if self.auto_mode_active:
                    self.add_log("🤖 다음 자동 개선 사이클을 시작합니다...")
                    self.auto_mode_thread = threading.Thread(target=self._auto_mode_loop, daemon=True)
                    self.auto_mode_thread.start()
        except Exception as e:
            logger.error(f"작업 중 심각한 오류 발생: {e}", exc_info=True)
            self.add_log(f"🛑 작업 중 심각한 오류 발생: {e}")
            self.rollback(all_files_to_manage)
            self.install_dependencies_if_changed()
        finally:
            if not restart_needed and (not self.auto_mode_active or self.user_approval_var.get()):
                self.root.after(0, self._enable_ui_components)
    
    def start_improvement_event(self, event=None):
        goal = self.goal_entry.get().strip()
        if not goal:
            messagebox.showwarning("입력 필요", "개선할 내용을 입력해주세요.")
            return
        is_auto_cycle = self.auto_mode_active
        if is_auto_cycle:
             self._set_ui_for_auto_mode(is_waiting_for_goal=True)
        else:
            self.run_button.config(state='disabled')
            self.goal_entry.config(state='disabled')
        self.add_log(f"\n--- 작업 시작: {goal} ---")
        threading.Thread(target=self.improvement_worker, args=(goal, is_auto_cycle), daemon=True).start()
    
    def _enable_ui_components(self):
        self.run_button.config(state='normal')
        self.goal_entry.config(state='normal')
        self.goal_entry.delete(0, tk.END)
        self.approval_check.config(state='normal')
        if self.auto_mode_active:
            self.run_button.config(text="👍 목표 승인 및 실행")
        else:
            self.run_button.config(text="🚀 수동 실행")

    def add_log(self, message):
        logger.info(message)
        if self.root.winfo_exists():
            def _log():
                self.log_area.configure(state='normal')
                self.log_area.insert(tk.END, message + "\n")
                self.log_area.configure(state='disabled')
                self.log_area.see(tk.END)
            self.root.after(0, _log)

    def rollback(self, file_list):
        logger.warning("⏪ 롤백 시작...")
        try:
            for filename in file_list:
                backup_file = filename + ".bak"
                if os.path.exists(backup_file):
                    shutil.move(backup_file, filename)
            self.last_requirements_hash = self.get_file_hash(REQUIREMENTS_FILENAME)
            logger.info("✅ 롤백 완료.")
        except Exception as e:
            logger.error(f"롤백 중 오류 발생: {e}", exc_info=True)

    def get_python_executable(self, venv_dir):
        if sys.platform == "win32":
            return os.path.join(venv_dir, "Scripts", "python.exe")
        else:
            return os.path.join(venv_dir, "bin", "python")
            
    def get_file_hash(self, filepath):
        if not os.path.exists(filepath): return None
        hasher = hashlib.sha256()
        with open(filepath, 'rb') as f: hasher.update(f.read())
        return hasher.hexdigest()
        
    def parse_ai_response(self, response_text):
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
        
    def install_dependencies_if_changed(self, goal: str = None):
        current_hash = self.get_file_hash(REQUIREMENTS_FILENAME)
        if current_hash == self.last_requirements_hash:
            return True
        logger.info(f"🔄 '{REQUIREMENTS_FILENAME}' 변경 감지. 라이브러리를 설치합니다...")
        from program_a import call_gemini_to_fix_requirements
        for attempt in range(2):
            if not os.path.exists(REQUIREMENTS_FILENAME) or os.path.getsize(REQUIREMENTS_FILENAME) == 0:
                logger.info("💡 requirements.txt 파일이 비어있어 설치를 건너뜁니다.")
                self.last_requirements_hash = current_hash
                return True
            try:
                subprocess.run(
                    [self.python_executable, "-m", "pip", "install", "-r", REQUIREMENTS_FILENAME],
                    check=True, capture_output=True, text=True, encoding='utf-8'
                )
                logger.info("✅ 라이브러리 설치 완료.")
                self.last_requirements_hash = self.get_file_hash(REQUIREMENTS_FILENAME)
                return True
            except subprocess.CalledProcessError as e:
                logger.error("라이브러리 설치 오류 발생!")
                logger.error(e.stderr)
                if attempt == 0 and goal:
                    logger.info("🩺 의존성 전문의 AI에게 수정을 요청합니다...")
                    with open(REQUIREMENTS_FILENAME, 'r', encoding='utf-8') as f:
                        faulty_content = f.read()
                    corrected_content = call_gemini_to_fix_requirements(faulty_content, e.stderr, goal)
                    if corrected_content is not None:
                        logger.info("📝 AI가 제안한 수정안으로 requirements.txt를 업데이트하고 재시도합니다.")
                        with open(REQUIREMENTS_FILENAME, 'w', encoding='utf-8') as f:
                            f.write(corrected_content)
                    else:
                        logger.warning("❌ AI가 수정안을 제안하지 못했습니다. 롤백을 진행합니다.")
                        return False
                else:
                    logger.error("❗️ AI의 수정 후에도 설치에 실패했거나, 수정할 컨텍스트가 부족합니다.")
        return False

if __name__ == "__main__":
    if not os.path.exists(PROGRAM_A_FILENAME):
        messagebox.showerror("오류", f"'{PROGRAM_A_FILENAME}' 파일이 필요합니다.")
    else:
        root = tk.Tk()
        app = SelfModifyingApp(root)
        root.mainloop()
        sys.exit(app.exit_code)