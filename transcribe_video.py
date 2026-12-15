import argparse
import subprocess
from pathlib import Path

def timestamp(seconds: float) -> str:
    hours, remaining = divmod(round(seconds * 1000), 3_600_000)
    minutes, remaining = divmod(remaining, 60_000)
    seconds, millis = divmod(remaining, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"


def main() -> None:
    parser = argparse.ArgumentParser(description='在本机将视频或音频转为带时间戳的逐字稿和 SRT 字幕。')
    parser.add_argument('media', type=Path, help='需要转写的视频或音频文件')
    parser.add_argument('--output-base', type=Path, help='输出路径，不含 .txt 或 .srt 扩展名')
    parser.add_argument('--model', default='mlx-community/whisper-large-v3-turbo', help='MLX 模型仓库 ID 或本地目录')
    parser.add_argument('--prompt', help='提供片中可能出现的人名、术语等识别提示')
    parser.add_argument('--language', default='zh', help='语言代码，默认 zh')
    args = parser.parse_args()

    if not args.media.is_file():
        parser.error(f'找不到输入文件 {args.media}')
    output_base = args.output_base or args.media.with_name(f'{args.media.stem} - 逐字稿')
    txt_path = output_base.parent / f'{output_base.name}.txt'
    srt_path = output_base.parent / f'{output_base.name}.srt'
    if any(path.exists() for path in (txt_path, srt_path)):
        parser.error('输出文件已存在，请用 --output-base 指定其他文件名。')

    import imageio_ffmpeg
    import mlx_whisper
    import numpy as np

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    pcm = subprocess.run(
        [ffmpeg, '-hide_banner', '-nostdin', '-v', 'error', '-xerror', '-i', str(args.media),
         '-map', '0:a:0', '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    audio = np.frombuffer(pcm, dtype='<i2').astype(np.float32) / 32768
    if not audio.size:
        raise SystemExit('视频中没有可转写的音频。')
    print(f'实际音轨时长 {audio.size / 16000:.2f} 秒', flush=True)

    result = mlx_whisper.transcribe(
        audio,
        path_or_hf_repo=args.model,
        language=args.language,
        initial_prompt=args.prompt or ('请使用简体中文和中文标点。' if args.language == 'zh' else None),
        verbose=False,
    )
    segments = [segment for segment in result['segments'] if segment['text'].strip()]
    if not segments:
        raise SystemExit('没有识别到口播。')

    txt_lines = []
    srt_blocks = []
    for index, segment in enumerate(segments, start=1):
        begin = timestamp(segment['start'])
        end = timestamp(segment['end'])
        text = segment['text'].strip()
        txt_lines.append(f'[{begin.replace(",", ".")}] {text}')
        srt_blocks.append(f'{index}\n{begin} --> {end}\n{text}')

    output_base.parent.mkdir(parents=True, exist_ok=True)
    with txt_path.open('x', encoding='utf-8') as output:
        output.write('\n'.join(txt_lines) + '\n')
    with srt_path.open('x', encoding='utf-8') as output:
        output.write('\n\n'.join(srt_blocks) + '\n')
    print(f'已生成 {len(segments)} 段时间轴。')


if __name__ == '__main__':
    main()
