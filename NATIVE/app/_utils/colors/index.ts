import React from "react";

// Barrel: re-export all color tokens so existing extensionless imports
// (`../_utils/colors`) keep resolving unchanged.
export * from "./legacy";
export * from "./palettes";
export * from "./perk";

const ColorsComponent: React.FC = () => null;

export default ColorsComponent;
