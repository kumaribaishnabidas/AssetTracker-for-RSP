export const formatDate = (date: string) => new Date(date).toLocaleDateString(); export const truncate = (str: string, len: number) => str.length > len ? str.slice(0, len) + ''': str;
