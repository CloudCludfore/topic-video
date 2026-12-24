import type { ReactNode } from "react";
import type { V3 } from "./kit";
import type { EaseName } from "./motion";

/** Toạ độ Blender (x, y, z) — Z lên, camera thường ở phía -Y. */
export type BV = [number, number, number];

/** Một keyframe của cam.path: at = tiến độ shot 0..1; p = vị trí camera, g = điểm nhìn; lens (mm) và roll (độ) tuỳ chọn
 *  (thiếu thì giữ giá trị key trước). ease = easing của đoạn ĐI TỚI key này (mặc định "linear": đi liền mạch qua key). */
export type CamKey = { at: number; p: BV; g: BV; lens?: number; roll?: number; ease?: EaseName };

/** Nhìn theo vật đang chạy: at(t) = điểm cần nhìn (Blender) theo t tuyệt đối; lag = giây camera "đuổi" chậm sau
 *  (mặc định 0.25); mix = 0..1 mức thay điểm nhìn g của camera (mặc định 1). */
export type CamFollow = { at: (t: number) => BV; lag?: number; mix?: number };

/** Phần chung mọi camera (đều tuỳ chọn; thiếu hết = camera cũ, render y hệt). */
type CamExtra = {
  /** easing toàn shot (mặc định: nửa smooth như cũ) — "linear" | "in" | "out" | "inOut" | … */
  ease?: EaseName;
  /** lens cuối shot (mm): lens → lens1 = zoom chậm. */
  lens1?: number;
  /** nghiêng khung (dutch, độ, dương = ngược chiều kim đồng hồ); roll1 = nghiêng cuối shot. */
  roll?: number;
  roll1?: number;
  /** 0..1: camera cầm tay thở nhẹ (xoay là chính, tất định theo t). 0.3 = nhẹ, 1 = rung rõ. */
  handheld?: number;
  /** điểm nhìn bám theo vật chuyển động (xem CamFollow). */
  follow?: CamFollow;
  /** chỉ look "cine": điểm lấy nét (Blender) hoặc hàm theo t → bật DOF (nền/tiền cảnh nhoè bokeh). Thiếu = không DOF. */
  focus?: BV | ((t: number) => BV);
  /** độ mở ống kính cho DOF, nên 0.5–1.3 (mặc định 0.8: nền ở 2× khoảng nét nhoè mềm mà vẫn đọc được; ≥2 = nhoè đậm, vùng nét mỏng). */
  aperture?: number;
};

/** Camera của shot: đi thẳng p0 → p1, nhìn g0 → g1 trong suốt shot; lens mm như Blender (cảm biến 36 mm).
 *  orbit: lượn vòng quanh c, bán kính r, góc a0 → a1 (độ, 0 = phía -Y), cao z0 → z1 (thay cho p0/p1).
 *  path: chuỗi keyframe đi theo spline mượt (cẩu, lượn cung, nhiều nhịp) — thay cho p0/p1/g0/g1.
 *  Dễ nhất: dùng helper dollyIn / pushInFace / overShoulder / twoShot / establishing / crane … (trả sẵn Cam). */
export type Cam = CamExtra &
  (
    | { p0: BV; p1: BV; g0: BV; g1: BV; lens: number; orbit?: { c: BV; r: number; a0: number; a1: number; z0: number; z1: number }; path?: undefined }
    | { path: CamKey[]; lens?: number; p0?: BV; p1?: BV; g0?: BV; g1?: BV; orbit?: undefined }
  );

/** Một shot: a, b = giây bắt đầu/kết thúc (thời gian tuyệt đối của cả video). render(t) nhận t tuyệt đối (giây).
 *  shake(t) (tuỳ chọn) trả độ lệch camera (toạ độ three). */
export type Shot = {
  a: number;
  b: number;
  cam: Cam;
  shake?: (t: number) => V3;
  /** chỉ renderer "film": toàn cảnh CỐ Ý (khoe căn phòng) → bước kiểm không báo "khung trống". Mỗi video ngắn tối đa 1 shot, video dài 1 shot mỗi 8 shot. */
  wide?: boolean;
  render: (t: number) => ReactNode;
};
