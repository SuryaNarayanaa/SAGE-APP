import React from "react";
import { Play, Clock } from "lucide-react";

export function VideoTutorials() {
  const tutorials = [
    {
      title: "SAGE Platform Overview",
      duration: "3:45",
      thumbnail: "bg-blue-100",
      desc: "A quick tour of the main features and interface."
    },
    {
      title: "Uploading & Processing Documents",
      duration: "5:20",
      thumbnail: "bg-green-100",
      desc: "Best practices for uploading PDFs and media files."
    },
    {
      title: "Mastering Graph Queries",
      duration: "8:15",
      thumbnail: "bg-purple-100",
      desc: "How to use natural language to traverse your knowledge graph."
    },
    {
      title: "Team Collaboration Features",
      duration: "4:10",
      thumbnail: "bg-orange-100",
      desc: "Inviting members and managing workspace permissions."
    }
  ];

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <h1 className="text-3xl font-bold mb-2">Video Tutorials</h1>
      <p className="text-muted-foreground mb-8">Learn how to get the most out of SAGE with these step-by-step guides.</p>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
        {tutorials.map((video, i) => (
          <div key={i} className="group cursor-pointer">
            <div className={`aspect-video rounded-xl ${video.thumbnail} mb-4 relative overflow-hidden`}>
              <div className="absolute inset-0 flex items-center justify-center bg-black/10 group-hover:bg-black/20 transition-colors">
                <div className="w-14 h-14 rounded-full bg-white/90 flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform">
                  <Play className="w-6 h-6 text-primary ml-1" fill="currentColor" />
                </div>
              </div>
              <div className="absolute bottom-3 right-3 bg-black/70 text-white text-xs px-2 py-1 rounded flex items-center">
                <Clock className="w-3 h-3 mr-1" /> {video.duration}
              </div>
            </div>
            <h3 className="font-bold text-lg leading-tight mb-2 group-hover:text-primary transition-colors">{video.title}</h3>
            <p className="text-muted-foreground text-sm">{video.desc}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
