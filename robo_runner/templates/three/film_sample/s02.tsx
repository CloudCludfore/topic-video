// Mẫu renderer "film", loại 2 — nơi chưa có bối cảnh nướng sẵn: tự dựng bằng khối @robo3d + DayLights + một FilmArea
// làm đèn chính bóng mềm. Hình đơn giản hơn loại 1 nên lấp hậu cảnh bằng đồ đạc, tránh mảng tường trống lớn.
import { B, DayLights, FilmArea, Room, Sofa, frameGroup, safeCam, type Shot } from "@robo3d";
import { Dad, Kid } from "./cast";

const shot: Shot = {
  a: 4,
  b: 7,
  cam: safeCam(frameGroup([[1.5, 1.6], [-1.6, 1]], { h: [4.9, 3.9], fill: 0.5, lens: 32, push: 0.05 }), { ceil: 7.2, bounds: [-9, 9, -8, 8] }),
  render: (t) => (
    <>
      <DayLights />
      <Room hx={9} hy={8} h={7.5} wall="#f3dcae" floor="wood" />
      {/* softbox ấm chếch trước bên trái, rọi vào ngực–mặt hai người */}
      <FilmArea at={B(-5, -5, 6)} to={B(0, 1, 2.8)} size={[4, 3]} power={26} />
      <Sofa at={[-3.6, 5]} color="#3fa7a0" />
      <Dad t={t} at={[1.5, 1.6]} rotz={-20} act={[{ do: "talk", from: 4.3, to: 6.4 }]} />
      <Kid t={t} at={[-1.6, 1]} rotz={35} act={[{ do: "jump", from: 4.9, height: 0.7 }]} />
    </>
  ),
};
export default shot;
