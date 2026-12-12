---
name: wan-video
description: Generate short AI video clips locally with Wan2.2 (github.com/Wan-Video/Wan2.2, Apache-2.0), the open-source video model from Wan-AI. Text-to-video, image-to-video (animate a still photo), speech-to-video (a photo speaks or sings to an audio file) and Wan-Animate (copy a person's motion from one video onto a character image, or swap the person). Use when the user says Wan, Wan2.2, "make a video with Wan", "animate this photo locally", "free AI video on my own GPU", or asks for an AI clip without paying for a hosted service. Needs an NVIDIA GPU; read "Can this computer run it?" first.
---

# Wan2.2: AI video clips on the user's own GPU

Wan2.2 turns a text prompt, a photo, or a photo plus audio into a short video clip (about 5 seconds per run).
It runs on the user's own NVIDIA graphics card, so there are no per-clip fees, but the hardware bar is high.
The source is https://github.com/Wan-Video/Wan2.2 (Apache-2.0 license; the model weights are on Hugging Face
under `Wan-AI/`).

The kit's standing rules in `CLAUDE.md` apply here too: ask before installing anything, never spend money or
start a paid service without a yes in chat, keep the computer usable, and stop every process you start.

## 1. Can this computer run it?

Check before promising anything. Run `nvidia-smi` (on the machine that will do the work) and read the GPU name
and memory.

| Model | What it does | GPU memory needed (single GPU) |
|---|---|---|
| **TI2V-5B** | Text-to-video and image-to-video, 720p at 24 fps | **24 GB** (RTX 4090, 3090, A5000...) with the low-memory flags below |
| T2V-A14B | Text-to-video, 480p/720p, best quality | 80 GB (A100/H100 class) |
| I2V-A14B | Image-to-video, 480p/720p, best quality | 80 GB |
| S2V-14B | Photo + audio → talking or singing video | 80 GB |
| Animate-14B | Copy motion from a video onto a character, or replace a person | 80 GB class |

- **No NVIDIA GPU** (a Mac, a laptop with integrated graphics, or this cloud container): it will not run here.
  Tell the user plainly and offer the options in section 6. Don't try CPU-only runs; they take many hours.
- **24 GB card:** use TI2V-5B only.
- **Less than 24 GB:** say so. Community builds (ComfyUI with quantized Wan models, DiffSynth-Studio offload)
  can squeeze it onto smaller cards, but they are outside this skill. Ask before going down that road.

## 2. Install (ask first)

Say what will be installed and how much disk it needs, then wait for a yes. The model download is large (tens
of GB for TI2V-5B, far more for the 14B models). Show the size from the model's Hugging Face page before
downloading.

```sh
git clone https://github.com/Wan-Video/Wan2.2.git
cd Wan2.2
pip install -r requirements.txt          # needs torch >= 2.4.0 with CUDA; if flash_attn fails, install the rest first and flash_attn last
pip install "huggingface_hub[cli]"
huggingface-cli download Wan-AI/Wan2.2-TI2V-5B --local-dir ./Wan2.2-TI2V-5B
```

Keep the clone and weights outside `shots/` (for example a `tools-ext/Wan2.2` folder the user agrees to).
Only add `requirements_s2v.txt` if the user wants speech-to-video, and `requirements_animate.txt` for Wan-Animate.

## 3. Generate

Run from the `Wan2.2` folder. Put outputs in `shots/<short-name>/` with `--save_file`. Long runs go in the
background and you wait for them; never kill a run half-way just because it is slow.

**Text-to-video (24 GB card):**
```sh
python generate.py --task ti2v-5B --size 1280*704 --ckpt_dir ./Wan2.2-TI2V-5B --offload_model True --convert_model_dtype --t5_cpu --prompt "<prompt>" --save_file "<path>.mp4"
```

**Image-to-video (animate a photo, 24 GB card):** same command plus `--image "<photo.jpg>"`. The output keeps
the photo's aspect ratio; `--size` sets the area. For a vertical Short use `--size 704*1280`.

**80 GB card, best quality:**
```sh
python generate.py --task t2v-A14B --size 1280*720 --ckpt_dir ./Wan2.2-T2V-A14B --offload_model True --convert_model_dtype --prompt "<prompt>" --save_file "<path>.mp4"
python generate.py --task i2v-A14B --size 1280*720 --ckpt_dir ./Wan2.2-I2V-A14B --offload_model True --convert_model_dtype --image "<photo.jpg>" --prompt "<prompt>" --save_file "<path>.mp4"
```

**Speech-to-video (80 GB):**
```sh
python generate.py --task s2v-14B --size 1024*704 --ckpt_dir ./Wan2.2-S2V-14B/ --offload_model True --convert_model_dtype --image "<face.jpg>" --audio "<voice.wav>" --prompt "<short scene description>" --save_file "<path>.mp4"
```
Clip length follows the audio unless `--num_clip` is set (use `--num_clip 1` for a quick preview).

**Wan-Animate:** preprocessing first, then generation. Follow the README section "Run Wan-Animate" and
`wan/modules/animate/preprocess/UserGuider.md` in the clone; they change between versions.

Useful options:
- `--base_seed 42` repeats a result; change the seed for another take.
- `--frame_num` must be 4n+1. Defaults: 121 frames at 24 fps for TI2V-5B (about 5 s), 81 at 16 fps for the 14B models.
- `--sample_steps`: leave at the default unless the user asks. Fewer steps is faster but rougher.
- Out of memory: keep `--offload_model True --convert_model_dtype --t5_cpu`, lower `--size`, or shorten `--frame_num`.
- Prompt extension (`--use_prompt_extend`) is off by default. The `dashscope` method sends the prompt to
  Alibaba Cloud and needs a paid API key, so don't use it without the user's yes. `local_qwen` downloads
  another large model; ask first.

## 4. Writing prompts that work

- Write the prompt in **English**, even for an Arabic-speaking user, and keep it concrete: subject, action,
  setting, camera move, light, lens, mood. One action per clip.
  Example: `Slow dolly-in toward a modern white villa at golden hour, palm trees swaying, warm sunlight on the facade, cinematic, shallow depth of field.`
- For image-to-video, describe the **motion** you want; the photo already defines the look.
- The model does not draw readable text (Arabic or English), logos or exact numbers. Add those afterwards in
  the edit or with the Blender skills.
- Show the user one test clip before making a batch.

## 5. Honesty

- An AI clip of a building, street or person is **not footage of the real thing**. Never present it as the
  actual property, district or client. Label it as AI-generated or illustrative when the user publishes it,
  and say so when you hand it over.
- Don't animate a real person's photo, or clone a voice, without that person's consent.
- Report what you checked by eye (you watched frames or the clip) versus by machine (the file exists, its length).

## 6. When this computer can't run it

Offer these, cheapest first, and get a yes before anything that costs money or uploads the user's files:
1. **Free web demos:** the Wan2.2-5B Hugging Face Space (https://huggingface.co/spaces/Wan-AI/Wan-2.2-5B) or
   https://wan.video. They have queues and limits, and the user's photos go to that service.
2. **ComfyUI on a gaming PC** the user owns with a 24 GB NVIDIA card. Official guide:
   https://docs.comfy.org/tutorials/video/wan/wan2_2
3. **Rent a cloud GPU** (hourly billing). This is spending money, so give an estimate and wait for a clear yes.
4. **Hosted video tools** already connected in this workspace. Those are paid per clip; quote the price first.
