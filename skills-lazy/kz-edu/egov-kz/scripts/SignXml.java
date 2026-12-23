import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.cert.X509Certificate;
import java.util.Enumeration;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.OutputKeys;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import org.w3c.dom.Document;
import org.apache.xml.security.signature.XMLSignature;
import org.apache.xml.security.transforms.Transforms;
import org.apache.xml.security.c14n.Canonicalizer;
import kz.gov.pki.kalkan.jce.provider.KalkanProvider;
import kz.gov.pki.kalkan.xmldsig.KncaXS;

public class SignXml {
    private static final String SIGN_METHOD_GOST2015_512 =
        "urn:ietf:params:xml:ns:pkigovkz:xmlsec:algorithms:gostr34102015-gostr34112015-512";
    private static final String DIGEST_METHOD_GOST2015_512 =
        "urn:ietf:params:xml:ns:pkigovkz:xmlsec:algorithms:gostr34112015-512";

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.err.println("Usage: NCALAYER_PASS=... java -cp ... SignXml.java <path.p12>");
            System.exit(1);
        }
        String p12Path = args[0];
        String password = System.getenv("NCALAYER_PASS");
        if (password == null || password.isEmpty()) {
            System.err.println("ERROR: NCALAYER_PASS environment variable is required.");
            System.exit(1);
        }

        ByteArrayOutputStream buf = new ByteArrayOutputStream();
        byte[] tmp = new byte[4096];
        int n;
        while ((n = System.in.read(tmp)) != -1) {
            buf.write(tmp, 0, n);
        }
        String xmlInput = buf.toString(StandardCharsets.UTF_8).trim();

        Provider kalkan = new KalkanProvider();
        Security.addProvider(kalkan);
        KncaXS.loadXMLSecurity();

        KeyStore ks = KeyStore.getInstance("PKCS12", kalkan.getName());
        try (FileInputStream fis = new FileInputStream(p12Path)) {
            ks.load(fis, password.toCharArray());
        }
        Enumeration<String> aliases = ks.aliases();
        String alias = null;
        while (aliases.hasMoreElements()) {
            String a = aliases.nextElement();
            if (ks.isKeyEntry(a)) {
                alias = a;
                break;
            }
        }
        if (alias == null) {
            throw new IllegalStateException("No private key entry found in " + p12Path);
        }
        PrivateKey privateKey = (PrivateKey) ks.getKey(alias, password.toCharArray());
        X509Certificate cert = (X509Certificate) ks.getCertificate(alias);

        DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);
        Document doc = dbf.newDocumentBuilder()
            .parse(new ByteArrayInputStream(xmlInput.getBytes(StandardCharsets.UTF_8)));

        XMLSignature sig = new XMLSignature(
            doc, "", SIGN_METHOD_GOST2015_512, Canonicalizer.ALGO_ID_C14N_OMIT_COMMENTS
        );
        doc.getDocumentElement().appendChild(sig.getElement());

        Transforms transforms = new Transforms(doc);
        transforms.addTransform(Transforms.TRANSFORM_ENVELOPED_SIGNATURE);
        transforms.addTransform(Transforms.TRANSFORM_C14N_WITH_COMMENTS);
        sig.addDocument("", transforms, DIGEST_METHOD_GOST2015_512);
        sig.addKeyInfo(cert);
        sig.sign(privateKey);

        Transformer tf = TransformerFactory.newInstance().newTransformer();
        tf.setOutputProperty(OutputKeys.OMIT_XML_DECLARATION, "yes");
        StringWriter sw = new StringWriter();
        tf.transform(new DOMSource(doc), new StreamResult(sw));
        System.out.print(sw.toString());
    }
}
