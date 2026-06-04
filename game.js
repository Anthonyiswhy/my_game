const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
const startButton = document.getElementById("startButton");
const muteButton = document.getElementById("muteButton");

const WIDTH = canvas.width;
const HEIGHT = canvas.height;

const config = {
  gravity: 900,
  baseFlap: -340,
  maxFallSpeed: 520,
  pipeWidth: 80,
  basePipeGap: 155,
  basePipeSpeed: 210,
  basePipeInterval: 1.35,
  maxDifficulty: 7,
  cloudInterval: 2.4,
};

const colors = {
  sky: "#87ceeb",
  white: "#ffffff",
  pipe: "#46aa4b",
  pipeDark: "#2d7832",
  black: "#111111",
  red: "#dc2828",
  gold: "#f5c242",
};

const birdImage = new Image();
birdImage.src = "bird_2_blue.png";

const music = new Audio("retro_chiptune_loop.mp3");
music.loop = true;
music.volume = 0.34;

const audio = {
  context: null,
  musicEnabled: true,
};

let lastTime = 0;
let game = resetGame();

function resetGame() {
  return {
    state: "start",
    bird: {
      x: 100,
      y: HEIGHT / 2,
      width: 24,
      height: 20,
      velocity: 0,
      rotation: 0,
      frame: 0,
      frameTimer: 0,
    },
    pipes: [],
    clouds: [],
    pipeTimer: 0,
    cloudTimer: 0,
    score: 0,
    elapsedTime: 0,
    startTime: 0,
    difficulty: 0,
    pipeCollisionsEnabled: true,
    levelMessage: "",
    levelMessageTimer: 0,
  };
}

function ensureAudio() {
  if (!audio.context) {
    audio.context = new (window.AudioContext || window.webkitAudioContext)();
  }

  if (audio.context.state === "suspended") {
    audio.context.resume();
  }
}

function playToneSequence(parts) {
  ensureAudio();
  let start = audio.context.currentTime;

  for (const part of parts) {
    const oscillator = audio.context.createOscillator();
    const gain = audio.context.createGain();
    const [frequency, endFrequency, duration, volume, type = "sine"] = part;

    oscillator.type = type;
    oscillator.frequency.setValueAtTime(Math.max(1, frequency), start);
    oscillator.frequency.linearRampToValueAtTime(Math.max(1, endFrequency), start + duration);

    gain.gain.setValueAtTime(0.001, start);
    gain.gain.linearRampToValueAtTime(volume, start + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.001, start + duration);

    oscillator.connect(gain);
    gain.connect(audio.context.destination);
    oscillator.start(start);
    oscillator.stop(start + duration);

    start += duration + 0.025;
  }
}

function playFlapSound() {
  playToneSequence([
    [1250, 520, 0.07, 0.08, "sawtooth"],
    [620, 260, 0.05, 0.04, "square"],
  ]);
}

function playScoreSound() {
  playToneSequence([
    [330, 330, 0.08, 0.07, "triangle"],
    [494, 494, 0.08, 0.07, "triangle"],
    [659, 880, 0.15, 0.065, "triangle"],
  ]);
}

function playCrashSound() {
  playToneSequence([
    [180, 60, 0.16, 0.11, "sawtooth"],
    [95, 48, 0.18, 0.08, "square"],
    [52, 32, 0.14, 0.06, "sawtooth"],
  ]);
}

function playLevelSound() {
  playToneSequence([
    [440, 660, 0.07, 0.07, "triangle"],
    [660, 880, 0.07, 0.07, "triangle"],
    [880, 1100, 0.12, 0.065, "triangle"],
  ]);
}

function startMusic() {
  if (!audio.musicEnabled) {
    return;
  }

  music.play().catch(() => {});
}

function stopMusic() {
  music.pause();
}

function toggleMusic() {
  audio.musicEnabled = !audio.musicEnabled;
  muteButton.textContent = audio.musicEnabled ? "Music On" : "Music Off";

  if (audio.musicEnabled && game.state !== "start") {
    startMusic();
  } else {
    stopMusic();
  }
}

function startPlaying() {
  if (game.state !== "start") {
    const collisionsEnabled = game.pipeCollisionsEnabled;
    game = resetGame();
    game.pipeCollisionsEnabled = collisionsEnabled;
  }

  ensureAudio();
  game.state = "playing";
  game.startTime = performance.now();
  game.levelMessage = "Level 1";
  game.levelMessageTimer = 1.2;
  flap();
  playLevelSound();
  startMusic();
  startButton.textContent = "Restart";
}

function endGame() {
  if (game.state !== "playing") {
    return;
  }

  game.state = "game_over";
  playCrashSound();
}

function flap() {
  const bird = game.bird;
  const fallingPenalty = Math.max(0, bird.velocity) * 0.28;
  const flapStrength = Math.min(-220, config.baseFlap + fallingPenalty);

  bird.velocity = flapStrength;
  bird.rotation = -30;
  playFlapSound();
}

function getDifficulty(score, elapsedTime) {
  const scoreLevel = Math.floor(score / 3);
  const timeLevel = Math.floor(elapsedTime / 10);
  return Math.min(config.maxDifficulty, Math.max(scoreLevel, timeLevel));
}

function getPipeSpeed() {
  return config.basePipeSpeed + game.difficulty * 18;
}

function getPipeGap() {
  return Math.max(118, config.basePipeGap - game.difficulty * 5);
}

function getPipeInterval() {
  return Math.max(1.0, config.basePipeInterval - game.difficulty * 0.04);
}

function spawnPipe() {
  const gap = getPipeGap();
  const maxTopHeight = HEIGHT - gap - 120;
  const topHeight = randomInt(70, maxTopHeight);

  game.pipes.push({
    x: WIDTH,
    topHeight,
    bottomY: topHeight + gap,
    scored: false,
  });
}

function spawnCloud() {
  game.clouds.push({
    x: WIDTH + 50,
    y: randomInt(35, 130),
    speed: randomInt(35, 70),
  });
}

function randomInt(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function update(dt) {
  if (game.state !== "playing") {
    return;
  }

  game.elapsedTime = Math.floor((performance.now() - game.startTime) / 1000);

  const nextDifficulty = getDifficulty(game.score, game.elapsedTime);
  if (nextDifficulty > game.difficulty) {
    game.difficulty = nextDifficulty;
    game.levelMessage = `Level ${game.difficulty + 1}`;
    game.levelMessageTimer = 1.4;
    playLevelSound();
  }

  const bird = game.bird;
  bird.velocity = Math.min(config.maxFallSpeed, bird.velocity + config.gravity * dt);
  bird.y += bird.velocity * dt;

  if (bird.velocity < 0) {
    bird.rotation = Math.max(-30, bird.rotation - 500 * dt);
  } else {
    bird.rotation = Math.min(90, bird.rotation + 220 * dt);
  }

  bird.frameTimer += dt;
  if (bird.frameTimer >= 0.12) {
    bird.frame = (bird.frame + 1) % 3;
    bird.frameTimer = 0;
  }

  game.pipeTimer += dt;
  if (game.pipeTimer >= getPipeInterval()) {
    spawnPipe();
    game.pipeTimer = 0;
  }

  game.cloudTimer += dt;
  if (game.cloudTimer >= config.cloudInterval) {
    spawnCloud();
    game.cloudTimer = 0;
  }

  const pipeSpeed = getPipeSpeed();
  for (const pipe of game.pipes) {
    pipe.x -= pipeSpeed * dt;

    if (!pipe.scored && pipe.x + config.pipeWidth < bird.x - bird.width / 2) {
      pipe.scored = true;
      game.score += 1;
      playScoreSound();
    }

    if (game.pipeCollisionsEnabled && pipeHitsBird(pipe, bird)) {
      endGame();
    }
  }

  for (const cloud of game.clouds) {
    cloud.x -= cloud.speed * dt;
  }

  game.pipes = game.pipes.filter((pipe) => pipe.x + config.pipeWidth > -10);
  game.clouds = game.clouds.filter((cloud) => cloud.x > -90);

  if (bird.y - bird.height / 2 <= 0 || bird.y + bird.height / 2 >= HEIGHT) {
    endGame();
  }

  game.levelMessageTimer = Math.max(0, game.levelMessageTimer - dt);
}

function pipeHitsBird(pipe, bird) {
  const birdLeft = bird.x - bird.width / 2;
  const birdRight = bird.x + bird.width / 2;
  const birdTop = bird.y - bird.height / 2;
  const birdBottom = bird.y + bird.height / 2;
  const pipeLeft = pipe.x;
  const pipeRight = pipe.x + config.pipeWidth;
  const overlapsX = birdRight > pipeLeft && birdLeft < pipeRight;
  const hitsTop = birdTop < pipe.topHeight;
  const hitsBottom = birdBottom > pipe.bottomY;

  return overlapsX && (hitsTop || hitsBottom);
}

function draw() {
  ctx.fillStyle = colors.sky;
  ctx.fillRect(0, 0, WIDTH, HEIGHT);

  for (const cloud of game.clouds) {
    drawCloud(cloud);
  }

  for (const pipe of game.pipes) {
    drawPipe(pipe);
  }

  drawBird();
  drawHud();

  if (game.levelMessageTimer > 0) {
    drawCenteredText(game.levelMessage, 44, colors.gold, 180);
  }

  if (game.state === "start") {
    drawCenteredText("Sky Sprint", 50, colors.black, 210);
    drawCenteredText("Space, click, or tap to flap", 22, colors.black, 270);
    drawCenteredText("Time your flaps before fast falls.", 22, colors.black, 300);
    drawCenteredText("A: pipe collision   M: music", 22, colors.black, 330);
  } else if (game.state === "game_over") {
    drawCenteredText("Game Over", 38, colors.red, 240);
    drawCenteredText(`Score: ${game.score}   Time: ${game.elapsedTime}s`, 22, colors.black, 280);
    drawCenteredText("Press Space or Start to restart", 22, colors.black, 315);
  }
}

function drawBird() {
  const bird = game.bird;
  const sourceSize = 32;
  const drawSize = 44;

  ctx.save();
  ctx.translate(bird.x, bird.y);
  ctx.rotate((-bird.rotation * Math.PI) / 180);
  ctx.scale(-1, 1);

  if (birdImage.complete) {
    ctx.drawImage(
      birdImage,
      bird.frame * sourceSize,
      0,
      sourceSize,
      sourceSize,
      -drawSize / 2,
      -drawSize / 2,
      drawSize,
      drawSize,
    );
  } else {
    ctx.fillStyle = colors.gold;
    ctx.beginPath();
    ctx.moveTo(-16, 0);
    ctx.lineTo(14, -11);
    ctx.lineTo(10, 0);
    ctx.lineTo(14, 11);
    ctx.closePath();
    ctx.fill();
  }

  ctx.restore();
}

function drawPipe(pipe) {
  ctx.fillStyle = colors.pipe;
  roundRect(pipe.x, 0, config.pipeWidth, pipe.topHeight, 8);
  roundRect(pipe.x, pipe.bottomY, config.pipeWidth, HEIGHT - pipe.bottomY, 8);

  ctx.fillStyle = colors.pipeDark;
  roundRect(pipe.x - 6, pipe.topHeight - 18, config.pipeWidth + 12, 18, 6);
  roundRect(pipe.x - 6, pipe.bottomY, config.pipeWidth + 12, 18, 6);
}

function drawCloud(cloud) {
  ctx.fillStyle = colors.white;
  circle(cloud.x, cloud.y, 18);
  circle(cloud.x + 20, cloud.y, 22);
  circle(cloud.x + 42, cloud.y, 18);
  circle(cloud.x + 12, cloud.y - 14, 16);
  circle(cloud.x + 31, cloud.y - 15, 17);
}

function drawHud() {
  ctx.fillStyle = colors.black;
  ctx.font = "30px Arial";
  ctx.textAlign = "left";
  ctx.fillText(`Score: ${game.score}`, 12, 36);

  ctx.textAlign = "right";
  ctx.fillText(`Time: ${game.elapsedTime}s`, WIDTH - 12, 36);

  ctx.font = "20px Arial";
  ctx.fillText(`Level: ${game.difficulty + 1}`, WIDTH - 12, 62);

  if (!game.pipeCollisionsEnabled) {
    ctx.fillStyle = colors.red;
    ctx.textAlign = "left";
    ctx.fillText("PIPE COLLISION OFF (A)", 12, HEIGHT - 16);
  }

  ctx.fillStyle = colors.black;
  ctx.textAlign = "right";
  ctx.fillText(audio.musicEnabled ? "Music: ON (M)" : "Music: OFF (M)", WIDTH - 12, HEIGHT - 16);
}

function drawCenteredText(text, size, color, y) {
  ctx.fillStyle = color;
  ctx.font = `700 ${size}px Arial`;
  ctx.textAlign = "center";
  ctx.fillText(text, WIDTH / 2, y);
}

function circle(x, y, radius) {
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.fill();
}

function roundRect(x, y, width, height, radius) {
  const r = Math.min(radius, width / 2, height / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + width, y, x + width, y + height, r);
  ctx.arcTo(x + width, y + height, x, y + height, r);
  ctx.arcTo(x, y + height, x, y, r);
  ctx.arcTo(x, y, x + width, y, r);
  ctx.closePath();
  ctx.fill();
}

function loop(timestamp) {
  const dt = Math.min(0.033, (timestamp - lastTime) / 1000 || 0);
  lastTime = timestamp;

  update(dt);
  draw();
  requestAnimationFrame(loop);
}

function handlePrimaryInput() {
  if (game.state === "start" || game.state === "game_over") {
    startPlaying();
  } else if (game.state === "playing") {
    flap();
  }
}

window.addEventListener("keydown", (event) => {
  if (event.code === "Space") {
    event.preventDefault();
    handlePrimaryInput();
  } else if (event.key.toLowerCase() === "a") {
    game.pipeCollisionsEnabled = !game.pipeCollisionsEnabled;
  } else if (event.key.toLowerCase() === "m") {
    toggleMusic();
  }
});

canvas.addEventListener("pointerdown", handlePrimaryInput);
startButton.addEventListener("click", startPlaying);
muteButton.addEventListener("click", toggleMusic);

requestAnimationFrame(loop);
