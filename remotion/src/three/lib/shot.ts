import type { ReactNode } from "react";
import type { V3 } from "./kit";

/** Toạ độ Blender (x, y, z) — Z lên, camera thường ở phía -Y. */
export type BV = [number, number, number];

/** Camera của shot: đi thẳng p0 → p1, nhìn g0 → g1 trong suốt shot; lens mm như Blender (cảm biến 36 mm).
 *  orbit: lượn vòng quanh c, bán kính r, góc a0 → a1 (độ, 0 = phía -Y), cao z0 → z1 (thay cho p0/p1). */
export type Cam = {
  p0: BV;
  p1: BV;
  g0: BV;
  g1: BV;
  lens: number;
  orbit?: { c: BV; r: number; a0: number; a1: number; z0: number; z1: number };
};

/** Một shot: a, b = giây bắt đầu/kết thúc (thời gian tuyệt đối của cả video). render(t) nhận t tuyệt đối (giây).
 *  shake(t) (tuỳ chọn) trả độ lệch camera (toạ độ three). */
export type Shot = {
  a: number;
  b: number;
  cam: Cam;
  shake?: (t: number) => V3;
  render: (t: number) => ReactNode;
};
