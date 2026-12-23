#!/usr/bin/env python3
"""Draw the cover illustration with OpenVINO.

Text encoders (CLIP-L + OpenCLIP-bigG) run in PyTorch; the SDXL denoising UNet
and the VAE decoder are the OpenVINO IR graphs exported by FCSF001's
tools/ov_convert.py.  Everything ships in the local _fcwork tree, so no model is
downloaded from the network.

usage: ov_draw.py PROMPT OUT.png [seed] [steps] [cfg] [W H]
"""
import os
import sys
import time

import numpy as np
import openvino as ov
import torch
from PIL import Image
from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline
from transformers import CLIPTextModel, CLIPTextModelWithProjection, CLIPTokenizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FCWORK = os.environ.get('FCWORK', '/mnt/disk3/work/21434/temp/w/_fcwork')
MODEL = os.environ.get('ART_MODEL', os.path.join(FCWORK, 'model'))
OVM = os.environ.get('OVM', os.path.join(FCWORK, 'ovm'))
SCALING = 0.13025

NEG = ("lowres, bad anatomy, bad hands, text, error, missing finger, extra digits, "
       "fewer digits, cropped, worst quality, low quality, bad score, signature, "
       "watermark, username, blurry, nsfw, mutated, deformed")


def text_embeds(prompt, negative):
    torch.set_grad_enabled(False)
    t1 = CLIPTokenizer.from_pretrained(os.path.join(MODEL, 'tokenizer'))
    t2 = CLIPTokenizer.from_pretrained(os.path.join(MODEL, 'tokenizer_2'))
    e1 = CLIPTextModel.from_pretrained(os.path.join(MODEL, 'text_encoder'))
    e2 = CLIPTextModelWithProjection.from_pretrained(os.path.join(MODEL, 'text_encoder_2'))
    sched = EulerDiscreteScheduler.from_pretrained(os.path.join(MODEL, 'scheduler'))
    pipe = StableDiffusionXLPipeline(vae=None, text_encoder=e1, text_encoder_2=e2,
                                     tokenizer=t1, tokenizer_2=t2, unet=None, scheduler=sched)
    out = pipe.encode_prompt(prompt, prompt_2=prompt, device='cpu', num_images_per_prompt=1,
                             do_classifier_free_guidance=True, negative_prompt=negative, negative_prompt_2=negative)
    pe, ne, pp, np_ = out
    stacked = torch.cat([ne, pe]).float().numpy()
    pooled = torch.cat([np_, pp]).float().numpy()
    time_ids = np.array([1024, 1024, 0, 0, 1024, 1024], np.float32)[None].repeat(2, 0)
    return stacked, pooled, time_ids


def main():
    prompt, out = sys.argv[1], sys.argv[2]
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 11
    steps = int(sys.argv[4]) if len(sys.argv) > 4 else 26
    cfg = float(sys.argv[5]) if len(sys.argv) > 5 else 5.5
    w, h = (int(x) for x in (sys.argv[6].split('x') if len(sys.argv) > 6 else ['896', '1152']))
    lat_w, lat_h = w // 8, h // 8

    t = time.time()
    ehs, pooled, time_ids = text_embeds(prompt, NEG)
    print('text embeds', round(time.time() - t, 1), 's', ehs.shape, pooled.shape, flush=True)

    core = ov.Core()
    step = core.compile_model(core.read_model(os.path.join(OVM, 'step_int8.xml')), 'CPU')
    vae = core.compile_model(core.read_model(os.path.join(OVM, 'vae_decoder.xml')), 'CPU')
    cond = np.zeros((2, 3, h, w), np.float32)

    sched = EulerDiscreteScheduler.from_pretrained(os.path.join(MODEL, 'scheduler'))
    sched.set_timesteps(steps)
    gen = torch.Generator().manual_seed(seed)
    lat = torch.randn((1, 4, lat_h, lat_w), generator=gen).numpy().astype(np.float32) * float(sched.init_noise_sigma)

    for i, ts in enumerate(sched.timesteps):
        inp = sched.scale_model_input(torch.from_numpy(lat), ts).numpy().astype(np.float32)
        feeds = {'sample': np.concatenate([inp, inp]), 'timestep': np.float32(ts),
                 'ehs': ehs, 'text_embeds': pooled, 'time_ids': time_ids,
                 'cond': cond, 'scale': np.float32(0.0)}
        pred = step(feeds)[step.output(0)]
        u, c = pred[0:1], pred[1:2]
        noise = u + cfg * (c - u)
        lat = sched.step(torch.from_numpy(noise), ts, torch.from_numpy(lat), return_dict=False)[0].numpy()
        if i % 5 == 0 or i == steps - 1:
            print('  step', i + 1, '/', steps, round(time.time() - t, 1), 's', flush=True)

    img = vae([lat / SCALING])[vae.output(0)][0].transpose(1, 2, 0)
    img = np.clip((img + 1) / 2, 0, 1) * 255
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    Image.fromarray(img.astype(np.uint8)).save(out)
    print('saved', out, round(time.time() - t, 1), 's', flush=True)


if __name__ == '__main__':
    main()
