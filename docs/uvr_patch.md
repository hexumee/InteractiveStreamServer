## Патчим UVR для реализации сообщения с сервером

На первом этапе обработки у мэшапов (`сore.activities.mashup.Mashup`) 
используется UVR для разбиения на инструменты и вокал.

Изменения следует проводить на конкретной ветке с поддержкой Roformer-моделей (https://github.com/Anjok07/ultimatevocalremovergui/tree/9ffd8f2ec66ed5af80ba46556aca58106672f3f6).

### Список патчей
1) Принудительное отключение DirectML (конфликтует с CUDA)
2) Добавляем сервер Socket.IO
3) Добавляем диспетчеризацию событий из AsyncIO event loop в Tkinter main loop

```diff
diff --git a/lib_v5/apollo_inference.py b/lib_v5/apollo_inference.py
index 8ce47a9..2a24d8b 100644
--- a/lib_v5/apollo_inference.py
+++ b/lib_v5/apollo_inference.py
@@ -11,9 +11,6 @@ from separate import (get_gpu_info, clear_gpu_cache,
 import warnings
 warnings.filterwarnings("ignore")
 
-if not is_macos:
-    import torch_directml # type:ignore
-
 DIRECTML_DEVICE, directml_available = get_gpu_info()
 is_choose_arch = cuda_available and directml_available
 is_directml_only = not cuda_available and directml_available
@@ -54,12 +51,7 @@ def check_gpu_availability(is_gpu_conversion, device_set, is_use_directml):
             if device_set != DEFAULT:
                 device_prefix = DIRECTML_DEVICE if is_use_directml and directml_available else CUDA_DEVICE
 
-            if directml_available and is_use_directml:
-                device = torch_directml.device() if not device_prefix else f'{device_prefix}:{device_set}'
-                is_other_gpu = True
-                #is_using_directml = True
-            elif cuda_available and not is_use_directml:
-                device = CUDA_DEVICE if not device_prefix else f'{device_prefix}:{device_set}'
+            device = CUDA_DEVICE if not device_prefix else f'{device_prefix}:{device_set}'
                 
     return device, is_other_gpu
```

```diff
diff --git a/separate.py b/separate.py
index 6ee4e05..ac08ca2 100644
--- a/separate.py
+++ b/separate.py
@@ -41,23 +41,12 @@ import gc
 if TYPE_CHECKING:
     from UVR import ModelData
 
-if not is_macos:
-    import torch_directml # type:ignore
-
 mps_available = torch.backends.mps.is_available() if is_macos else False
 cuda_available = torch.cuda.is_available()
 default_sr = 44100
 
 def get_gpu_info():
-    directml_device, directml_available = DIRECTML_DEVICE, False
-    
-    if not is_macos:
-        directml_available = torch_directml.is_available()
-
-        if directml_available:
-            directml_device = str(torch_directml.device()).partition(":")[0]
-
-    return directml_device, directml_available
+    return DIRECTML_DEVICE, False
 
 DIRECTML_DEVICE, directml_available = get_gpu_info()
 
@@ -195,15 +184,10 @@ class SeperateAttributes:
             else:
                 device_prefix = None
                 if self.device_set != DEFAULT:
-                    device_prefix = DIRECTML_DEVICE if self.is_use_directml and directml_available else CUDA_DEVICE
-
-                if directml_available and self.is_use_directml:
-                    self.device = torch_directml.device() if not device_prefix else f'{device_prefix}:{self.device_set}'
-                    self.is_other_gpu = True
-                    self.is_using_directml = True
-                elif cuda_available and not self.is_use_directml:
-                    self.device = CUDA_DEVICE if not device_prefix else f'{device_prefix}:{self.device_set}'
-                    self.run_type = ['CUDAExecutionProvider']
+                    device_prefix = CUDA_DEVICE
+
+                self.device = CUDA_DEVICE if not device_prefix else f'{device_prefix}:{self.device_set}'
+                self.run_type = ['CUDAExecutionProvider']
 
         if model_data.process_method == MDX_ARCH_TYPE:
             self.is_mdx_ckpt = model_data.is_mdx_ckpt
```

```diff
diff --git a/UVR.py b/UVR.py
index 09f0de4..24395eb 100644
--- a/UVR.py
+++ b/UVR.py
@@ -59,12 +59,15 @@ import yaml
 from ml_collections import ConfigDict
 from collections import Counter
 from os.path import expanduser
+import socketio
+import threading
+import uvicorn
+import asyncio
+import queue
+
 # import faulthandler
 # faulthandler.enable()
 
-if not is_macos:
-    import torch_directml # type:ignore
-
 is_choose_arch = cuda_available and directml_available
 is_directml_only = not cuda_available and directml_available
 is_cuda_only = cuda_available and not directml_available
@@ -312,9 +315,13 @@ if not os.path.isdir(ENSEMBLE_TEMP_PATH):
 if not os.path.isdir(SAMPLE_CLIP_PATH):
     os.mkdir(SAMPLE_CLIP_PATH)
 
+SOCKET_SERVER = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*", ping_timeout=10, ping_interval=10, max_http_buffer_size=100000000)
+SS_APP = socketio.ASGIApp(SOCKET_SERVER)
+
 model_hash_table = {}
 data = load_data()
 
+
 def drop(event, accept_mode: str = 'files'):
     path = event.data
     if accept_mode == 'folder':
@@ -3546,10 +3553,6 @@ class MainWindow(TkinterDnD.Tk if is_dnd_compatible else tk.Tk):
                 self.cuda_device_list = [f"{torch.cuda.get_device_properties(i).name}:{i}" for i in range(torch.cuda.device_count())]
                 self.cuda_device_list.insert(0, DEFAULT)
                 print(self.cuda_device_list)
-            
-            if directml_available:
-                self.directml_list = [f"{torch_directml.device_name(i)}:{i}" for i in range(torch_directml.device_count())]
-                self.directml_list.insert(0, DEFAULT)
         except Exception as e:
             print(e)
             
@@ -6840,6 +6843,9 @@ class MainWindow(TkinterDnD.Tk if is_dnd_compatible else tk.Tk):
             
             if MODEL_MISSING_CHECK in error_message_box_text: 
                 self.update_checkbox_text()
+        else:
+            print("Notifiying about finish...")
+            asyncio.run_coroutine_threadsafe(SOCKET_SERVER.emit("uvr_processing_finished"), SOCKET_IO_SERVER.loop)
  
     def process_tool_start(self):
         """Start the conversion for all the given mp3 and wav files"""
@@ -7902,6 +7908,188 @@ def extract_stems(audio_file_base, export_path):
 
     return list(set(filtered_lst))
 
+
+class TkDispatcher:
+    def __init__(self, root):
+        self.root = root
+        self.queue = queue.Queue()
+
+        self.root.after(10, self._process)
+
+    async def call(self, func, *args, **kwargs):
+        loop = asyncio.get_running_loop()
+        future = loop.create_future()
+
+        self.queue.put((loop, future, func, args, kwargs,))
+
+        return await future
+
+    def _process(self):
+        while True:
+            try:
+                (loop, future, func, args, kwargs,) = self.queue.get_nowait()
+            except queue.Empty:
+                break
+
+            try:
+                result = func(*args, **kwargs)
+                loop.call_soon_threadsafe(future.set_result, result,)
+            except Exception as e:
+                loop.call_soon_threadsafe(future.set_exception, e,)
+
+        self.root.after(10, self._process)
+
+
+class SocketIOServer:
+    def __init__(self, app, host="localhost", port=8015):
+        self.app = app
+        self.host = host
+        self.port = port
+
+        self.config = uvicorn.Config(app=self.app, host=self.host, port=self.port, log_level="debug")
+
+        self.server = uvicorn.Server(self.config)
+        self.thread = None
+
+        self.loop = None
+
+    def start(self):
+        self.thread = threading.Thread(target=self.server.run, name="socketio-server", daemon=True)
+        self.thread.start()
+
+    def stop(self):
+        self.server.should_exit = True
+
+        if self.thread is not None:
+            self.thread.join(timeout=5)
+
+
+SOCKET_IO_SERVER = SocketIOServer(SS_APP, host="localhost", port=8015)
+
+
+@SOCKET_SERVER.on('uvr_init')
+async def uvr_init(_):
+    SOCKET_IO_SERVER.loop = asyncio.get_running_loop()
+
+
+@SOCKET_SERVER.on('uvr_set_input_file')
+async def uvr_set_input_file(_, data):
+    print(f"Trying to set input file: {data['path']}")
+
+    def _set_input_file():
+        root.inputPaths = tuple(data["path"])
+        root.process_input_selections()
+        root.update_inputPaths()
+
+    await tk_dispatcher.call(_set_input_file)
+
+
+@SOCKET_SERVER.on('uvr_set_output_folder')
+async def uvr_set_output_folder(_, data):
+    print(f"Trying to set output folder: {data['path']}")
+
+    def _set_output_folder():
+        root.export_path_var.set(data["path"])
+        os.makedirs(data["path"], exist_ok=True)
+
+    await tk_dispatcher.call(_set_output_folder)
+
+
+@SOCKET_SERVER.on('uvr_set_processing_method')
+async def uvr_set_processing_method(_, data):
+    print(f"Trying to set processing method: {data['method']}")
+
+    def _set_processing_method():
+        match data["method"]:
+            case "MDX":
+                method = MDX_ARCH_TYPE
+            case "VR":
+                method = VR_ARCH_PM
+            case "Demucs":
+                method = DEMUCS_ARCH_TYPE
+            case "Ensemble":
+                method = ENSEMBLE_MODE
+            case _:
+                return
+
+        root.chosen_process_method_var.set(method)
+        root.selection_action_process_method(method, True, True)
+
+    await tk_dispatcher.call(_set_processing_method)
+
+
+@SOCKET_SERVER.on('uvr_select_stems')
+async def uvr_select_stems(_, data):
+    print(f"Trying to set stems: {data['stems']}")
+
+    def _select_stems():
+        if "Vocals" in data["stems"]:
+            root.is_primary_stem_only_var.set(True)
+            root.is_primary_stem_only_Demucs_var.set(True)
+
+            if "Instrumental" in data["stems"]:
+                root.is_secondary_stem_only_var.set(False)
+                root.is_secondary_stem_only_Demucs_var.set(False)
+                root.is_primary_stem_only_var.set(False)
+                root.is_primary_stem_only_Demucs_var.set(False)
+            else:
+                root.is_secondary_stem_only_var.set(False)
+                root.is_secondary_stem_only_Demucs_var.set(False)
+
+        elif "Instrumental" in data["stems"]:
+            root.is_secondary_stem_only_var.set(True)
+            root.is_secondary_stem_only_Demucs_var.set(True)
+
+            if "Vocals" in data["stems"]:
+                root.is_primary_stem_only_var.set(False)
+                root.is_primary_stem_only_Demucs_var.set(False)
+                root.is_secondary_stem_only_var.set(False)
+                root.is_secondary_stem_only_Demucs_var.set(False)
+            else:
+                root.is_primary_stem_only_var.set(False)
+                root.is_primary_stem_only_Demucs_var.set(False)
+
+        elif "No Reverb" in data["stems"]:
+            root.is_primary_stem_only_var.set(True)
+            root.is_primary_stem_only_Demucs_var.set(True)
+            root.is_secondary_stem_only_var.set(False)
+            root.is_secondary_stem_only_Demucs_var.set(False)
+
+        elif "Reverb" in data["stems"]:
+            root.is_primary_stem_only_var.set(False)
+            root.is_primary_stem_only_Demucs_var.set(False)
+            root.is_secondary_stem_only_var.set(True)
+            root.is_secondary_stem_only_Demucs_var.set(True)
+
+    await tk_dispatcher.call(_select_stems)
+
+
+@SOCKET_SERVER.on('uvr_use_gpu')
+async def uvr_use_gpu(_, data):
+    print(f"Trying to set GPU conversion to {data['value']}")
+
+    await tk_dispatcher.call(root.is_gpu_conversion_var.set, data["value"])
+
+
+@SOCKET_SERVER.on('uvr_set_mdx_model')
+async def uvr_set_mdx_model(_, data):
+    print(f"Trying to set MDX model: {data['model']}")
+
+    await tk_dispatcher.call(root.mdx_net_model_var.set, data["model"])
+
+
+@SOCKET_SERVER.on('uvr_set_vr_model')
+async def uvr_set_vr_model(_, data):
+    print(f"Trying to set VR model: {data['model']}")
+    
+    await tk_dispatcher.call(root.vr_model_var.set, data["model"])
+
+
+@SOCKET_SERVER.on('uvr_start_processing')
+async def uvr_start_processing(_):
+    await tk_dispatcher.call(root.process_initialize)
+
+
 if __name__ == "__main__":
 
     try:
@@ -7909,8 +8097,12 @@ if __name__ == "__main__":
     except Exception as e:
         if OPERATING_SYSTEM == 'Windows':
             print(e)
+
+    SOCKET_IO_SERVER.start()
     
     root = MainWindow()
+    tk_dispatcher = TkDispatcher(root)
+
     root.update_checkbox_text()
     root.is_root_defined_var.set(True)
     root.is_check_splash = True
@@ -7918,4 +8110,8 @@ if __name__ == "__main__":
     root.update() if is_windows else root.update_idletasks()
     root.deiconify()
     root.configure(bg=BG_COLOR)
-    root.mainloop()
+
+    try:
+        root.mainloop()
+    finally:
+        SOCKET_IO_SERVER.stop()
```
