# JARVIS 3

Phone-only Hinglish AI assistant (Termux). Free, local-first, self-learning.

## Install (phone)
```bash
pkg install -y python termux-api
git clone https://github.com/bhupendarsingh785/Jarvis-3 ~/jarvis
cd ~/jarvis && bash setup.sh
```

## Update
```bash
cd ~/jarvis && python jarvis.py --update
```

## Roz
```bash
bash ~/jarvis/start.sh          # panel + voice + auto-collect
python jarvis.py --collect-new 6   # naya data
python jarvis.py --learn 20        # seekho
python jarvis.py --backup-all      # dimaag + data repo me
```

## Commands
`--state` mood/shareer, `--emotions` bhaav shabdkosh, `--decide "q"` apna faisla,
`--probe` providers test, `--deep "topic" --project`, `--agent auto "kaam"`, `--bugs`.
