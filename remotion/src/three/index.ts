// Entry riêng cho bài thử three.js — không đăng ký vào Root chính để không ảnh hưởng các style video hiện có.
//   npx remotion render src/three/index.ts ThreePoc out/three_poc.mp4 --gl=angle
import { registerRoot } from "remotion";
import { ThreeRoot } from "./Root";

registerRoot(ThreeRoot);
