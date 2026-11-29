const [, , cmd, ...rest] = process.argv;
if (cmd === "add") console.log(`added: ${rest.join(" ")}`);
