// hooks/useNavBlob.js
import { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';

export const useNavBlob = (navItems) => {
  const location = useLocation();
  const [activeIndex, setActiveIndex] = useState(0);
  const [blobPosition, setBlobPosition] = useState({ left: 0, width: 0 });

  useEffect(() => {
    const currentPath = location.pathname;
    const index = navItems.findIndex(item => item.path === currentPath);
    if (index !== -1) {
      setActiveIndex(index);
    }
  }, [location.pathname, navItems]);

  const updateBlobPosition = (activeElement, container) => {
    if (!activeElement || !container) return;

    const containerRect = container.getBoundingClientRect();
    const activeRect = activeElement.getBoundingClientRect();
    
    const textElement = activeElement.querySelector('.nav-item-text');
    const textWidth = textElement ? textElement.getBoundingClientRect().width : activeRect.width;
    
    const itemCenter = activeRect.left + (activeRect.width / 2);
    const containerLeft = containerRect.left;
    const blobLeft = (itemCenter - containerLeft) - (textWidth / 2) - 12;
    
    setBlobPosition({
      left: Math.max(8, blobLeft),
      width: textWidth + 24,
    });
  };

  return { 
    activeIndex, 
    setActiveIndex, 
    blobPosition, 
    updateBlobPosition 
  };
};