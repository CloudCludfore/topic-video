// Dữ liệu Python truyền sang qua props.json. Thời gian tính bằng giây, tương đối với đầu cảnh.
export type Word = { text: string; start: number; end: number };
export type Cue = { start: number; end: number; words: Word[] };

export type DiagramNode = { id: string; label: string };
export type DiagramEdge = { from: string; to: string };
export type Diagram = { nodes: DiagramNode[]; edges: DiagramEdge[] };

export type SceneData = {
  heading: string;
  image: string | null; // tên file trong public dir (thư mục job); null nếu template không dùng ảnh
  audio: string;
  duration: number;
  cues: Cue[];
  keywords?: string[] | null; // template "gradient": 1-3 từ khóa bay vào theo lời đọc
  stat?: string | null; // template "gradient": số liệu ngắn nổi bật
  diagram?: Diagram | null; // template "flow": sơ đồ luồng cho cảnh này
  captionJoke?: string | null; // template "meme": câu chêm hài giữa cảnh
  broll?: BrollBeat[] | null; // template "classic": clip stock đổi theo từng câu
  keywordEmojis?: string[] | null; // emoji cho từng keyword, cùng thứ tự
  style?: string | null; // template "mix": id style của riêng cảnh này
};

// Nhóm chủ đề: tech = mưa mã nhị phân + glitch, nature = lá rơi, còn lại = hạt sáng bokeh
export type Theme = "tech" | "nature" | "science" | "business" | "general";

// Một đoạn b-roll: phát `video` từ giây `start` tới `end` của cảnh. videoDuration = 0 nghĩa là không rõ.
export type BrollBeat = { start: number; end: number; video: string; videoDuration: number };

export type SfxFiles = {
  whoosh?: string | null; pop?: string | null; tick?: string | null; impact?: string | null;
};

export type VideoProps = {
  title: string;
  scenes: SceneData[];
  music?: string | null; // nhạc nền (tên file trong public dir), tự giảm âm lượng khi có giọng đọc
  musicVolume?: number;
  sfx?: SfxFiles | null;
  theme?: Theme | null;
};
