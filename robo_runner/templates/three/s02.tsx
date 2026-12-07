// Shot mẫu s02 (2.10–4.00 s): cận Con bấm công tắc — chữ "TÁCH!" bật ra, lấp lánh, camera rung nhẹ.
import { B, DayLights, PopText, R, Room, Sparkles, pop, shake } from "@robo3d";
import { Kid } from "./cast";

export default {
  a: 2.1,
  b: 4.0,
  cam: { p0: [5.2, 4.2, 4.6], p1: [4.8, 4.6, 4.5], g0: [1.4, 7.2, 4.3], g1: [1.4, 7.2, 4.3], lens: 26 },
  shake: (t: number) => shake(t, 3.0, 3.3, 0.08),
  render: (t: number) => {
    const press = t > 3.0;
    return (
      <>
        <DayLights />
        <Room hx={9} hy={8} h={7.5} wall="#fff0c8" floor="wood" />
        {/* công tắc trên tường sau */}
        <mesh position={B(1.5, 7.95, 4.4)}>
          <boxGeometry args={[0.5, 0.8, 0.08]} />
          <meshStandardMaterial color="#ffffff" />
        </mesh>
        <mesh position={B(1.5, 7.9, press ? 4.3 : 4.5)}>
          <boxGeometry args={[0.18, 0.3, 0.1]} />
          <meshStandardMaterial color="#d0d0d0" />
        </mesh>
        <Kid
          t={t}
          at={[1.5, 6.6, 1.2]}
          rotz={180}
          face={press ? "laugh" : "happy"}
          pose={{ armR: [R(-165), 0, 0] }}
          act={[{ do: "pose", from: 2.9, to: 3.3, pose: { armR: [R(-150), 0, 0] } }, { do: "cheer", from: 3.3, to: 4.0 }]}
        />
        <PopText lines={["TÁCH!"]} pos={B(0.6, 7.0, 5.6)} s={pop(t, 3.0, 0.3)} w={2.4} h={1.0} />
        <Sparkles t={t} t0={3.0} pos={B(1.5, 7.7, 4.4)} n={12} r={0.8} />
      </>
    );
  },
};
