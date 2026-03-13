import React from "react";
import { ChevronDown } from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
} from "@/components/ui/select";

export function VersionSelector({ currentVersion, versions, onVersionChange }) {
  if (!versions || versions.length === 0) {
    return null;
  }

  return (
    <Select value={currentVersion.toString()} onValueChange={onVersionChange}>
      <SelectTrigger 
        className="h-[18px] min-h-[18px] pl-1 pr-0 text-xs border-none bg-transparent hover:bg-transparent dark:bg-transparent dark:hover:bg-transparent rounded-[4px] focus:ring-0 focus:ring-offset-0 [&>svg]:hidden"
      >
        <div className="flex items-center">
          <span className="text-[12px] opacity-80">v{currentVersion}</span>
          <ChevronDown className="h-3 w-3 opacity-60 ml-[1px] mr-0" />
        </div>
      </SelectTrigger>
      <SelectContent>
        {versions.map((version) => (
          <SelectItem 
            key={version} 
            value={version.toString()}
            className="text-xs"
          >
            版本 {version}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
} 